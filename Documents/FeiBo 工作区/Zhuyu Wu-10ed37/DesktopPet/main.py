"""
GOLDIE Live2D / Spine 規格骨骼動畫桌面寵物
架構：
1. 宿主層：PySide6 QWebEngineView (透明無框置頂、全域游標視線追蹤、60 FPS WebGL 渲染)
2. 互動層：InteractiveOverlay 頂層透明事件攔截層 (完整處理滑鼠拖曳、右鍵選單、懸空掙扎)
3. 托盤層：QSystemTrayIcon (Windows 系統通知區圖示，支援右鍵選單與隨時一鍵關閉)
4. 尺寸控制：嚴格限定 96px (小型・預設) 與 128px (標準)，持久化至 config.json
"""
import json
import sys
from pathlib import Path
from PySide6.QtCore import QPoint, QTimer, QUrl, Qt, QObject, QEvent
from PySide6.QtGui import QColor, QCursor, QIcon, QAction
from PySide6.QtWidgets import QApplication, QMenu, QWidget, QSystemTrayIcon, QStyle
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings

class GlobalPetEventFilter(QObject):
    """全域滑鼠過濾器，確保點擊小狗任何區域都能直接拖曳與彈出右鍵選單"""
    def __init__(self, pet):
        super().__init__()
        self.pet = pet

    def eventFilter(self, watched, event):
        if not self.pet:
            return False

        # 僅處理屬於寵物視窗或其子元件的滑鼠事件
        if isinstance(watched, QWidget):
            try:
                is_child = (watched == self.pet or self.pet.isAncestorOf(watched))
            except Exception:
                is_child = False

            if is_child:
                etype = event.type()
                if etype == QEvent.Type.MouseButtonPress:
                    if event.button() == Qt.MouseButton.LeftButton:
                        self.pet.start_drag(event.globalPosition().toPoint())
                        return True
                    elif event.button() == Qt.MouseButton.RightButton:
                        self.pet.show_context_menu(event.globalPosition().toPoint())
                        return True
                elif etype == QEvent.Type.MouseMove:
                    if self.pet.is_dragging:
                        self.pet.update_drag(event.globalPosition().toPoint())
                        return True
                elif etype == QEvent.Type.MouseButtonRelease:
                    if event.button() == Qt.MouseButton.LeftButton and self.pet.is_dragging:
                        self.pet.stop_drag()
                        return True

        return super().eventFilter(watched, event)

class InteractiveOverlay(QWidget):
    """置頂透明覆蓋層，確保所有原生滑鼠事件（點擊、拖曳、右鍵選單）100% 被捕獲"""
    def __init__(self, pet_parent):
        super().__init__(pet_parent)
        self.pet = pet_parent
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.on_context_menu)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.pet.start_drag(event.globalPosition().toPoint())
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.pet.show_context_menu(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.pet.is_dragging:
            self.pet.update_drag(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.pet.is_dragging:
            self.pet.stop_drag()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def on_context_menu(self, pos):
        global_pos = self.mapToGlobal(pos)
        self.pet.show_context_menu(global_pos)

class GoldieSpinePet(QWidget):
    def __init__(self, root_dir=None):
        super().__init__()
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            self.root = Path(sys._MEIPASS)
        else:
            self.root = Path(root_dir) if root_dir else Path(__file__).resolve().parent

        self.config_path = self.root / 'config.json'
        self.load_config()

        # 尺寸規格：僅限 96px 與 128px
        saved_size = self.config.get('selected_size', 96)
        self.character_size = 96 if saved_size not in [96, 128] else saved_size

        # 視窗核心屬性 (無外框、置頂、背景透明、工具視窗)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setMouseTracking(True)

        # 1. 底層 WebGL 視圖
        self.view = QWebEngineView(self)
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.settings().setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        self.view.settings().setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        self.view.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        self.view.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)

        engine_index = (self.root / 'spine_engine' / 'index.html').resolve()
        self.view.setUrl(QUrl.fromLocalFile(str(engine_index)))

        # 2. 頂層透明互動覆蓋層
        self.overlay = InteractiveOverlay(self)
        self.overlay.raise_()

        # 安裝全域事件過濾器，確保無論點擊命中哪一層都能正常互動
        self.event_filter = GlobalPetEventFilter(self)
        QApplication.instance().installEventFilter(self.event_filter)

        # 拖曳與狀態追蹤
        self.is_dragging = False
        self.drag_mouse_offset = QPoint()

        # 尺寸與視窗定位
        self.apply_character_size(self.character_size, snap=True)

        # 3. 系統通知區托盤圖示 (System Tray Icon)
        self.init_system_tray()

        # 60 FPS 游標追蹤計時器
        self.track_timer = QTimer(self)
        self.track_timer.timeout.connect(self.poll_global_cursor)
        self.track_timer.start(16)

        # 頁面載入完成後傳送初始尺寸
        self.view.loadFinished.connect(self.on_page_loaded)

    def init_system_tray(self):
        """建立 Windows 系統匣圖示，保證使用者隨時能透過右下角關閉或調整大小"""
        self.tray_icon = QSystemTrayIcon(self)
        icon_path = self.root / 'assets' / 'spine' / 'parts' / 'head_base.png'
        if icon_path.exists():
            self.tray_icon.setIcon(QIcon(str(icon_path)))
        else:
            self.tray_icon.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))

        tray_menu = QMenu()
        tray_menu.setTitle("GOLDIE 桌面寵物")

        size_menu = tray_menu.addMenu("寵物大小")
        small_act = size_menu.addAction("小型 (96 px)")
        small_act.setCheckable(True)
        small_act.setChecked(self.character_size == 96)
        small_act.triggered.connect(lambda: self.apply_character_size(96))

        normal_act = size_menu.addAction("標準 (128 px)")
        normal_act.setCheckable(True)
        normal_act.setChecked(self.character_size == 128)
        normal_act.triggered.connect(lambda: self.apply_character_size(128))

        tray_menu.addSeparator()
        reset_act = tray_menu.addAction("貼齊右下角工作列")
        reset_act.triggered.connect(lambda: self.apply_character_size(self.character_size, snap=True))

        tray_menu.addSeparator()
        quit_act = tray_menu.addAction("關閉桌面寵物")
        quit_act.triggered.connect(self.quit_pet)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.setToolTip("GOLDIE 桌面寵物 (右鍵開啟選單)")
        self.tray_icon.show()

    def load_config(self):
        try:
            with self.config_path.open(encoding='utf-8') as f:
                self.config = json.load(f)
        except Exception:
            self.config = {"selected_size": 96}

    def save_config(self):
        try:
            with self.config_path.open('w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"無法儲存設定: {e}")

    def on_page_loaded(self, ok):
        if ok:
            self.view.page().runJavaScript(f"if (window.setPetScale) window.setPetScale({self.character_size});")

    def apply_character_size(self, size_px: int, snap: bool = False):
        self.character_size = size_px
        self.config['selected_size'] = size_px
        self.save_config()

        # 畫布安全裕量：放大至 1.5 倍，防止耳朵物理晃動與歪頭被邊界截斷
        canvas_dim = int(size_px * 1.5)
        old_center_x = self.x() + self.width() // 2
        old_bottom = self.y() + self.height()

        self.setFixedSize(canvas_dim, canvas_dim)
        self.view.setFixedSize(canvas_dim, canvas_dim)
        self.overlay.setFixedSize(canvas_dim, canvas_dim)
        self.overlay.raise_()

        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            ground_y = geom.bottom() - canvas_dim + int(size_px * 0.15)

            if snap:
                start_x = geom.right() - canvas_dim - 40
                self.move(start_x, ground_y)
            else:
                new_x = old_center_x - canvas_dim // 2
                new_y = min(old_bottom - canvas_dim, ground_y)
                self.move(new_x, new_y)

        # 同步更新 WebGL 縮放
        self.view.page().runJavaScript(f"if (window.setPetScale) window.setPetScale({size_px});")

    def poll_global_cursor(self):
        """讀取全域游標位置，計算相對寵物中心的正規化視線座標 (-1.0 ~ 1.0)"""
        cur = QCursor.pos()
        center = self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))

        dx = cur.x() - center.x()
        dy = cur.y() - center.y()

        norm_x = max(-1.0, min(1.0, dx / 350.0))
        norm_y = max(-1.0, min(1.0, dy / 300.0))

        js = f"if (window.updateCursorTarget) window.updateCursorTarget({norm_x:.3f}, {norm_y:.3f});"
        self.view.page().runJavaScript(js)

    def start_drag(self, global_pos):
        self.is_dragging = True
        self.drag_mouse_offset = global_pos - self.frameGeometry().topLeft()
        self.view.page().runJavaScript("if (window.setDragState) window.setDragState(true);")

    def update_drag(self, global_pos):
        new_top_left = global_pos - self.drag_mouse_offset
        self.move(new_top_left)

    def stop_drag(self):
        self.is_dragging = False
        self.view.page().runJavaScript("if (window.setDragState) window.setDragState(false);")

    def show_context_menu(self, global_pos):
        menu = QMenu(self)
        menu.setTitle("GOLDIE 骨骼動態寵物")

        size_menu = menu.addMenu("寵物大小")
        small_act = size_menu.addAction("小型 (96 px)")
        small_act.setCheckable(True)
        small_act.setChecked(self.character_size == 96)
        small_act.triggered.connect(lambda: self.apply_character_size(96))

        normal_act = size_menu.addAction("標準 (128 px)")
        normal_act.setCheckable(True)
        normal_act.setChecked(self.character_size == 128)
        normal_act.triggered.connect(lambda: self.apply_character_size(128))

        menu.addSeparator()
        reset_act = menu.addAction("貼齊右下角工作列")
        reset_act.triggered.connect(lambda: self.apply_character_size(self.character_size, snap=True))

        menu.addSeparator()
        quit_act = menu.addAction("關閉桌面寵物")
        quit_act.triggered.connect(self.quit_pet)

        menu.exec(global_pos)

    def quit_pet(self):
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.hide()
        QApplication.quit()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    pet = GoldieSpinePet()
    pet.show()
    sys.exit(app.exec())
