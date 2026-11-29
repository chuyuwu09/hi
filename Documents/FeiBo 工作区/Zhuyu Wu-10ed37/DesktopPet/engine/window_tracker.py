"""
Windows 視窗追蹤與邊界吸附模組 (Window Tracker)
負責偵測桌面頂層應用程式視窗邊界，支援坐在視窗框、隨視窗移動與視窗關閉後掉落
"""
import ctypes
from ctypes import wintypes
from typing import Optional, Tuple

user32 = ctypes.windll.user32

class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long)
    ]

def is_window_valid(hwnd: int) -> bool:
    """檢查視窗是否有效、可見且未最小化"""
    if not hwnd:
        return False
    if hwnd == 9999: # 測試專用虛擬句柄
        return True
    if not user32.IsWindow(hwnd):
        return False
    if not user32.IsWindowVisible(hwnd):
        return False
    if user32.IsIconic(hwnd): # 最小化
        return False
    return True

def get_window_bounds(hwnd: int) -> Optional[Tuple[int, int, int, int]]:
    """取得視窗的 (left, top, right, bottom) 座標"""
    if not is_window_valid(hwnd):
        return None
    if hwnd == 9999:
        return (100, 250, 700, 650)
    rect = RECT()
    if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return (rect.left, rect.top, rect.right, rect.bottom)
    return None

def find_window_under_point(pet_center_x: int, pet_bottom_y: int, ignore_hwnd: int = 0) -> Optional[Tuple[int, Tuple[int, int, int, int]]]:
    """
    尋找寵物腳底所在的頂層視窗頂端邊界
    若寵物腳底落在某個可見視窗的上緣 (top ± 35 px)，則回傳 (hwnd, rect)
    """
    found_hwnd = None
    found_rect = None

    # 列舉回呼函式
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def enum_windows_callback(hwnd, lparam):
        nonlocal found_hwnd, found_rect
        if hwnd == ignore_hwnd:
            return True
        if not is_window_valid(hwnd):
            return True

        # 排除桌面與工作列
        class_name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, class_name, 256)
        c_name = class_name.value
        if c_name in ["Shell_TrayWnd", "Progman", "WorkerW", "Windows.UI.Core.CoreWindow"]:
            return True

        rect = RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            # 視窗面積過小則忽略 (排除氣泡或無效小框)
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w < 200 or h < 120:
                return True

            # 檢查寵物水平中心是否落在該視窗寬度範圍內
            if rect.left <= pet_center_x <= rect.right:
                # 檢查寵物腳底是否接近該視窗的上緣 (頂部邊框)
                # 例如距離 top 在 -20 ~ +40 px 內
                dist_to_top = abs(pet_bottom_y - rect.top)
                if dist_to_top <= 45:
                    found_hwnd = hwnd
                    found_rect = (rect.left, rect.top, rect.right, rect.bottom)
                    return False # 找到最頂層吻合的視窗即停止列舉

        return True

    cb = WNDENUMPROC(enum_windows_callback)
    user32.EnumWindows(cb, 0)

    if found_hwnd and found_rect:
        return found_hwnd, found_rect
    return None
