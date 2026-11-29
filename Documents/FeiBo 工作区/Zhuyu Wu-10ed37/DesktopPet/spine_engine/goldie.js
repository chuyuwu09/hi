'use strict';
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d');
const demo = new URLSearchParams(location.search).has('demo');
document.body.classList.toggle('demo', demo);
const clip = (n, low, high) => Math.max(low, Math.min(high, n));
const actions = window.goldieActions;
const pictures = Object.fromEntries(Object.entries(actions).map(([name, def]) => [
  name, Array.from({length: def.frames}, (_, i) => {
    const image = new Image();
    image.src = '../' + (def.dir || 'assets/' + name) + '/' + String(i).padStart(2, '0') + '.png';
    return image;
  })
]));
const pet = {x: innerWidth * (demo ? .32 : .5), y: innerHeight - 8, scale: demo ? .84 : 1,
  action: 'idle', started: performance.now(), facing: 1, edge: null, ground: innerHeight - 8};
let mode = demo ? 'sit' : 'off';
let windows = [];
let cursor = null;
let lastTick = performance.now();
let nextAuto = performance.now() + 1300;
let currentWindow = null;
let descentStart = null;
let climbFromGround = false;
let dragging = false;
let restMode = 'sit_then_sleep';
let sleepAfterMs = 900_000;
let restSince = performance.now();
const groundRestActions = new Set(['idle', 'sit_idle', 'sleep_idle', 'chase_cursor']);

window.setGoldieRest = (value, sleepAfterSeconds = 900) => {
  if (!['sit_then_sleep', 'sit', 'sleep'].includes(value) ||
      !Number.isFinite(sleepAfterSeconds) || sleepAfterSeconds < 0) return false;
  restMode = value;
  sleepAfterMs = sleepAfterSeconds * 1000;
  restSince = performance.now();
  return true;
};

function play(action, now = performance.now()) {
  if (action === pet.action) return;
  pet.action = action;
  pet.started = now;
}

function resize() {
  canvas.width = Math.round(innerWidth * devicePixelRatio);
  canvas.height = Math.round(innerHeight * devicePixelRatio);
  ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
  pet.ground = innerHeight - 8;
  if (pet.edge === null) {
    if (!demo) pet.x = innerWidth / 2;
    pet.y = demo ? pet.ground : innerHeight / 2 + 86 * pet.scale;
  }
}
addEventListener('resize', resize);
resize();

function demoWindow() {
  const width = Math.min(570, innerWidth * .72);
  return {id: 'demo', x: (innerWidth - width) / 2, y: innerHeight * .48,
    width, height: innerHeight * .37, visible: true};
}

function updateTargets() {
  return demo ? [demoWindow()] : windows;
}

function chooseWindow(available) {
  return available.filter(w => w.visible !== false && w.width >= 100 * pet.scale &&
      w.y >= 145 * pet.scale && w.y < pet.ground)
    .reduce((best, w) => !best || distance(w) < distance(best) ? w : best, null);
}
function distance(w) {
  return Math.abs(w.x + w.width / 2 - pet.x) + (pet.ground - w.y) * .25;
}
function grip(w) {
  const margin = 49 * pet.scale;
  pet.x = clip(pet.x, w.x + margin, w.x + w.width - margin);
  pet.edge = w.y;
  currentWindow = w.id;
}
function leaveWindow(now) {
  if (pet.edge === null || pet.action === 'descend_window') return;
  descentStart = pet.action;
  play('descend_window', now);
}

window.setWindowRects = rects => {
  windows = Array.isArray(rects) ? rects.filter(w => w && w.id != null &&
    [w.x, w.y, w.width, w.height].every(Number.isFinite)) : [];
};
window.setWindowMode = value => {
  if (!['off', 'sit', 'peek', 'pull'].includes(value)) return false;
  mode = value;
  nextAuto = performance.now() + 450;
  if (mode === 'off') leaveWindow(performance.now());
  else if (pet.edge !== null && pet.action !== 'descend_window') {
    play({sit:'climb_window', peek:'peek_window', pull:'hang_window'}[mode]);
  }
  return true;
};
window.setPetScale = size => { if (Number.isFinite(size) && size > 0) pet.scale = size / 285; };
window.updateCursorTarget = (x, y) => {
  if (!Number.isFinite(x) || !Number.isFinite(y)) return;
  const next = {x: pet.x + x * 130, y: pet.y + y * 130, time: performance.now()};
  const delta = cursor ? Math.hypot(next.x - cursor.x, next.y - cursor.y) : 0;
  if (cursor && delta < 1) return;
  next.speed = cursor ? delta * 1000 / Math.max(12, next.time - cursor.time) : Infinity;
  cursor = next;
};
window.setDragState = value => {
  dragging = Boolean(value);
  if (dragging) {
    pet.edge = null;
    currentWindow = null;
    play('drag_struggle');
  } else {
    restSince = performance.now();
    play('idle');
    nextAuto = performance.now() + 1200;
  }
};
window.playGoldieAction = name => {
  if (!pictures[name]) return false;
  play(name);
  return true;
};
addEventListener('pointermove', event => {
  if (!demo) return;
  const time = performance.now();
  const speed = cursor ? Math.hypot(event.clientX-cursor.x,event.clientY-cursor.y) * 1000 /
    Math.max(12,time-cursor.time) : 0;
  cursor = {x:event.clientX, y:event.clientY, time, speed};
});
document.querySelector('nav').addEventListener('click', event => {
  const value = event.target.dataset.mode;
  if (!value) return;
  for (const button of document.querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button === event.target));
  }
  if (value === 'rest-sit' || value === 'rest-sleep') {
    window.setWindowMode('off');
    window.setGoldieRest(value === 'rest-sit' ? 'sit' : 'sleep');
    return;
  }
  if (value === 'descend') {
    mode = 'off';
    leaveWindow(performance.now());
    return;
  }
  window.setWindowMode(value);

});
document.querySelector('[data-mode="sit"]').setAttribute('aria-pressed','true');

function update(now, dt, available) {
  if (dragging) return;
  if (pet.edge !== null) {
    const w = available.find(w => w.id === currentWindow && w.visible !== false);
    if (w && pet.action !== 'descend_window') grip(w);
    if (!w && currentWindow !== null) leaveWindow(now);
    return;
  }
  const target = mode !== 'off' && now >= nextAuto ? chooseWindow(available) : null;
  if (target) {
    const dx = target.x + target.width / 2 - pet.x;
    if (Math.abs(dx) > 10) {
      pet.facing = Math.sign(dx);
      pet.x += Math.sign(dx) * Math.min(Math.abs(dx), 150 * dt);
      restSince = now;
      play('chase_cursor', now);
      return;
    }
    grip(target);
    climbFromGround = mode === 'sit';
    play({sit:'climb_window', peek:'peek_window', pull:'hang_window'}[mode], now);
    return;
  }
  if (groundRestActions.has(pet.action) && cursor && cursor.speed < 300 && now - cursor.time < 480) {
    const dx = cursor.x - pet.x;
    const dy = cursor.y - (pet.y - 74 * pet.scale);
    if (Math.abs(dx) > 18 && Math.hypot(dx, dy) < 190) {
      pet.facing = Math.sign(dx);
      pet.x = clip(pet.x + pet.facing * Math.min(Math.abs(dx), 120 * dt), 30, Math.max(30, innerWidth - 30));
      restSince = now;
      play('chase_cursor', now);
      return;
    }
  }
  if (groundRestActions.has(pet.action)) {
    const sleeping = restMode === 'sleep' ||
      (restMode === 'sit_then_sleep' && now - restSince >= sleepAfterMs);
    play(sleeping ? 'sleep_idle' : 'sit_idle', now);
  }
}

function drawPanel(w) {
  if (!w) return;
  ctx.fillStyle = '#fffaf0';
  ctx.fillRect(w.x, w.y, w.width, w.height);
  ctx.fillStyle = '#e2d6c5';
  ctx.fillRect(w.x, w.y, w.width, 27);
  ctx.strokeStyle = '#8e7a65';
  ctx.strokeRect(w.x + .5,w.y + .5,w.width - 1,w.height - 1);
  ctx.fillStyle = '#48392e';
  ctx.font = '13px system-ui';
  ctx.fillText('視窗框預覽',w.x + 13,w.y + 18);
}
function tick(now) {
  const dt = Math.min(.05, (now - lastTick) / 1000);
  lastTick = now;
  const available = updateTargets();
  update(now, dt, available);
  let def = actions[pet.action];
  let elapsed = (now - pet.started) / 1000;
  if (pet.action === 'hang_window' && mode === 'pull' && elapsed >= .55) {
    play('pull_up_window', now);
  } else if (!def.loop && elapsed >= def.frames / def.fps) {
    if (pet.action === 'descend_window') {
      pet.edge = null;
      currentWindow = null;
      pet.y = pet.ground;
      nextAuto = now + 2800;
      restSince = now;
    }
    if (pet.action === 'climb_window') climbFromGround = false;
    play(def.next || 'idle', now);
  }
  def = actions[pet.action];
  elapsed = (now - pet.started) / 1000;
  const frame = Math.max(0, Math.floor(elapsed * def.fps));
  const ix = def.loop ? frame % def.frames : Math.min(def.frames - 1, frame);
  let anchor = def.anchor;
  let anchorY = anchor.perFrameY?.[ix] ?? anchor.y;
  let y = pet.edge ?? pet.y;
  let image = pictures[pet.action][ix];
  if (pet.action === 'climb_window' && pet.edge !== null && climbFromGround && ix < 3) {
    const shift = Math.max(0,pet.ground - y - (203-anchorY)*pet.scale);
    y += shift * (1-ix/3)**2;
  }
  if (pet.action === 'descend_window' && pet.edge !== null) {
    const t = ix / (def.frames - 1);
    const initialBottom = pet.edge + (203-def.anchor.y)*pet.scale;
    const feet = initialBottom + (pet.ground-initialBottom) * t * t;
    y = feet - (203-anchorY)*pet.scale;
    if (ix === 0 && ['peek_window','lie_window','hang_window'].includes(descentStart)) {
      image = pictures[descentStart][0];
      anchor = actions[descentStart].anchor;
      anchorY = anchor.y;
      y = pet.edge;
    }
  }
  ctx.clearRect(0,0,innerWidth,innerHeight);
  if (demo) drawPanel(available[0]);
  if (image.complete && image.naturalWidth) {
    ctx.save();
    ctx.translate(pet.x,y);
    const flip = pet.action === 'chase_cursor' && pet.facing > 0;
    ctx.scale((flip ? -1 : 1)*pet.scale,pet.scale);
    ctx.drawImage(image,-anchor.x,-anchorY);
    ctx.restore();
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);
