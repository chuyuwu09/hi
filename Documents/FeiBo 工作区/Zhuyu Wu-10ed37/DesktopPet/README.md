# GOLDIE 動作修訂包

解壓縮後開啟「查看預覽.html」。預覽會自動走到模擬視窗並坐下，也可以切換探頭、懸掛後爬起或滑落。把游標慢慢移到桌面上的 Goldie 附近可試追逐。

## 修訂影格

- 坐姿改為將完整 Goldie 影格做連續變形，腰線與腳的交界不再使用硬切片。看書、晃腳、坐下及起立共用這個處理。
- 同時重整趴姿、抓握手及攀爬。探頭姿勢會在視窗邊緣遮住身體。
- 四組補齊的動作為 `chase_cursor`、`sit_window`、`pull_up_window`、`descend_window`，另有 `peek_window`。追逐游標沿用原 ZIP 中已可辨識的側跑影格。
- 原 ZIP 的 `v2_frames/remind_rest` 含有圖鑑標題和鄰格碎片，這包以完整角色與咖啡牌重做。原 ZIP 的其他舊版裁圖保留在原檔。

## Windows 宿主接入

這包提供完整影格渲染器與視窗動作狀態切換。附件的 PyInstaller 設定指向外部 `main.py`，所以 Windows 主程式的視窗列舉與覆蓋層座標整合仍需在原專案完成。

- `spine_engine/index.html` 開啟時預設為透明模式，保留 `setPetScale(sizePx)`、`updateCursorTarget(normX, normY)` 和 `setDragState(dragging)`。
- 宿主用 `setWindowRects([{id, x, y, width, height, visible}])` 傳入現行視窗矩形，欄位使用相對於渲染區的 CSS 像素。視窗移動、縮小或關閉後更新清單。
- `setWindowMode('sit')` 自動攀上坐定，`'peek'` 在視窗後露出頭和前爪，`'pull'` 經過懸掛和拉起後趴在上方，`'off'` 離開邊緣並關閉自動行為。
- `manifest.json` 列出各序列 FPS、循環、錨點及轉場。若 `anchor.perFrameY` 存在，以該格數值對齊視窗頂邊。

## 動作設定指令碼

宿主在載入 `spine_engine/index.html` 之後執行 `GOLDIE_setup.js`。如果宿主使用 PyQt 或 PySide 的 QWebEngineView，可在 `loadFinished` 成功後用 `page().runJavaScript()` 執行這個檔案的文字。設定中的 `windowMode` 和 `petSizePx` 可直接修改。

```js
// 宿主將範例矩形換成自己的視窗清單，並在視窗狀態改變時重新傳入。
GoldieSetup.updateWindows([
  {id: 'window-1', x: 120, y: 260, width: 640, height: 400, visible: true}
]);
GoldieSetup.setMode('sit');   // 自動坐上
GoldieSetup.setMode('peek');  // 從視窗後探頭
GoldieSetup.setMode('pull');  // 懸掛後爬起
GoldieSetup.slideDown();      // 滑落並暫停自動攀附
GoldieSetup.play('chase_cursor');
GoldieSetup.getAction('pull_up_window'); // 查詢 FPS、影格數與視窗錨點
```

## 待機姿勢

設定指令碼預設關閉自動攀窗。地面待機時先原地坐著發呆，15 分鐘後趴下閉眼睡覺。開啟自動攀窗後，視窗上的動作仍由視窗模式控制。

```js
GoldieSetup.setMode('off');          // 在地面待機
GoldieSetup.setRest('sit');          // 一直坐著發呆
GoldieSetup.setRest('sleep');        // 待機就睡
GoldieSetup.setRest('sit_then_sleep', 900); // 先坐，900 秒後睡
```
