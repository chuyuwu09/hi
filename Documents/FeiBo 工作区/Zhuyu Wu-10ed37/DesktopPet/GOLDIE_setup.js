/* 在修訂包的 spine_engine/index.html 載入後，由 Windows 宿主執行此檔。 */
(() => {
  'use strict';

  const settings = {
    // sit: 自動坐上視窗，peek: 只露出頭和前爪，pull: 懸掛再爬上，off: 關閉
    windowMode: 'off',
    restMode: 'sit_then_sleep',
    sleepAfterSeconds: 900,
    petSizePx: 220,
  };

  if (typeof window.setWindowMode !== 'function') {
    throw new Error('請等 GOLDIE 的 spine_engine/index.html 載入完成，再執行設定。');
  }

  window.setPetScale(settings.petSizePx);
  window.setWindowMode(settings.windowMode);
  window.setGoldieRest(settings.restMode, settings.sleepAfterSeconds);

  window.GoldieSetup = {
    settings,
    // 宿主在視窗清單改變時呼叫。位置與大小使用渲染區內的 CSS 像素。
    // [{id: 'window-1', x: 120, y: 260, width: 640, height: 400, visible: true}]
    updateWindows(rectangles) {
      window.setWindowRects(rectangles);
    },
    setMode(mode) {
      if (!window.setWindowMode(mode)) throw new RangeError('請使用 sit、peek、pull 或 off。');
      settings.windowMode = mode;
    },
    setRest(mode, sleepAfterSeconds = settings.sleepAfterSeconds) {
      if (!window.setGoldieRest(mode, sleepAfterSeconds)) {
        throw new RangeError('請使用 sit_then_sleep、sit 或 sleep，並傳入非負秒數。');
      }
      settings.restMode = mode;
      settings.sleepAfterSeconds = sleepAfterSeconds;
    },
    slideDown() {
      this.setMode('off');
    },
    play(action) {
      if (!window.playGoldieAction(action)) throw new RangeError('未知的 GOLDIE 動作：' + action);
    },
    getAction(action) {
      return window.goldieActions[action];
    },
  };
})();
