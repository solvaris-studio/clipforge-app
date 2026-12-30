"""Sample gameplay for the screenshots, the demo GIF and the demo video.

Three small games drawn on a canvas (a night drive, a forest platformer and a space shooter), each in two palettes. All
of it is drawn here: no outside picture, font, sound or real game, so there is no license to check and nothing personal
in the pictures. The frames are drawn in Microsoft Edge (Playwright, like the browser tests) and FFmpeg turns them into
H.264 + AAC. Every scene repeats itself after LOOP seconds, so a longer clip is the same loop played again.
A drawn loop is kept in build/demo_scenes/ (ignored by git), so the next run starts right away. A change here draws it again.
"""
import base64
import hashlib
import os
import subprocess

CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "demo_scenes")
FPS = 30
LOOP = 8
SCENES = 6   # seeds 0-5; "race" is a bar race, for the data video in the outputs

PAGE = r"""<canvas id="c"></canvas><script>
const TAU = Math.PI * 2, LOOP = 8;
const c = document.getElementById('c'), g = c.getContext('2d');
let W, H, U;                                   // U: 1/720 of the short side
const rnd = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const mod = (a, n) => ((a % n) + n) % n;
const grad = (x0, y0, x1, y1, ...stops) => { const f = g.createLinearGradient(x0, y0, x1, y1); stops.forEach(([p, s]) => f.addColorStop(p, s)); return f; };
const glow = (x, y, r, color, a = 1) => { const f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, color); f.addColorStop(1, 'transparent');
  g.save(); g.globalCompositeOperation = 'lighter'; g.globalAlpha = a; g.fillStyle = f; g.fillRect(x - r, y - r, r * 2, r * 2); g.restore(); };
const poly = (pts, fill) => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); g.fillStyle = fill; g.fill(); };
const box = (x, y, w, h, r, fill) => { g.beginPath(); g.roundRect(x, y, w, h, r); g.fillStyle = fill; g.fill(); };

function hud(t, accent, score) {
  const p = 26 * U, w = Math.min(280 * U, W * .36), hp = .72 + .2 * Math.sin(t * TAU / LOOP);
  box(p, p, w, 22 * U, 11 * U, 'rgba(5,8,18,.55)');
  box(p + 4 * U, p + 4 * U, (w - 8 * U) * hp, 14 * U, 7 * U, accent);
  g.font = `700 ${30 * U}px "Segoe UI", sans-serif`; g.textAlign = 'right'; g.textBaseline = 'top';
  g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 8 * U; g.fillStyle = '#fff';
  g.fillText((score + Math.floor(t * 40) * 25).toLocaleString('en-US'), W - p, p - 6 * U); g.shadowBlur = 0;
}

const DRIVE = [
  {sky: ['#12072f', '#5b1a78', '#ff5f8f', '#ffb36b'], sun: ['#ffe58a', '#ff4d8d'], line: '#ff62d6', road: '#160b2e', land: '#22093f', hill: '#2c0f52', car: '#22d3ee', other: '#ffb020'},
  {sky: ['#03121f', '#07405a', '#12a4a0', '#ffd479'], sun: ['#fff3b0', '#ff9a4d'], line: '#37f0c8', road: '#07161f', land: '#062630', hill: '#083443', car: '#ff4d6d', other: '#8bd3ff'}];
function drive(t, p) {
  const hz = H * .52, cx = W / 2, sway = Math.sin(t * TAU / LOOP);
  g.fillStyle = grad(0, 0, 0, hz, [0, p.sky[0]], [.45, p.sky[1]], [.85, p.sky[2]], [1, p.sky[3]]); g.fillRect(0, 0, W, hz);
  for (let i = 0; i < 90; i++) { g.globalAlpha = .25 + .6 * rnd(i + 9); g.fillStyle = '#fff'; g.fillRect(rnd(i) * W, rnd(i + 200) * hz * .6, 2 * U, 2 * U); } g.globalAlpha = 1;
  const sx = cx - sway * 40 * U, sr = 165 * U, sy = hz - 70 * U;
  glow(sx, sy, sr * 2.3, p.sun[1], .55);
  g.save(); g.beginPath(); g.arc(sx, sy, sr, 0, TAU); g.clip(); g.fillStyle = grad(0, sy - sr, 0, sy + sr * .6, [0, p.sun[0]], [1, p.sun[1]]); g.fillRect(sx - sr, sy - sr, sr * 2, sr * 2);
  g.restore();
  for (let k = 0; k < 2; k++) {
    const pts = [[0, hz]]; for (let i = 0; i <= 60; i++) pts.push([i / 60 * W, hz - (18 + 90 * rnd(Math.floor(i / 2) * 7 + k * 91) * (k ? .55 : 1) * (.35 + Math.abs(i - 30) / 30)) * U]);
    pts.push([W, hz]); poly(pts, k ? p.land : p.hill);
  }
  g.fillStyle = grad(0, hz, 0, H, [0, p.hill], [1, p.land]); g.fillRect(0, hz, W, H - hz);
  const bend = (z) => sway * 150 * U * z * z, y = (z) => hz + (H - hz) * (1 - z) ** 2.1, half = (yy) => 14 * U + (yy - hz) / (H - hz) * 470 * U;
  g.strokeStyle = p.line; g.lineWidth = 2 * U; g.globalAlpha = .4;
  for (let i = 0; i < 16; i++) { const z = 1 - mod(i / 16 + t * .5, 1), yy = y(z); g.beginPath(); g.moveTo(0, yy); g.lineTo(W, yy); g.stroke(); }
  for (let i = -24; i <= 24; i++) { g.beginPath(); g.moveTo(cx + bend(1) + i * 26 * U, hz); g.lineTo(cx + i * 330 * U, H); g.stroke(); }
  g.globalAlpha = 1;
  const strip = (off, w, fill, dash) => { const N = 70; for (let i = 0; i < N; i++) { const z0 = i / N, z1 = (i + 1.05) / N; if (dash && mod(Math.log2(1 / (1.02 - z0)) * 2.2 - t * 0 + z0 * 14 + t * 3, 1) > .5) continue;
      const a = y(z0), b = y(z1), ca = cx + bend(z0), cb = cx + bend(z1), ha = half(a), hb = half(b);
      poly([[ca + ha * (off - w), a], [ca + ha * (off + w), a], [cb + hb * (off + w), b], [cb + hb * (off - w), b]], fill); } };
  strip(0, 1.04, p.line); strip(0, 1, p.road); strip(-.34, .012, '#fff', true); strip(.34, .012, '#fff', true);
  for (let i = 0; i < 9; i++) for (const s of [-1, 1]) { const z = 1 - mod(i / 9 + t * .25, 1); if (z > .97) continue; const yy = y(z), k = (yy - hz) / (H - hz), x = cx + bend(z) + s * half(yy) * 1.35;
    g.fillStyle = '#0b0618'; g.fillRect(x - 4 * U * k, yy - 330 * U * k, 8 * U * k, 330 * U * k); glow(x - s * 30 * U * k, yy - 325 * U * k, 95 * U * k, p.line, .9); }
  const car = (x, yy, s, color, lean, me) => { g.save(); g.translate(x, yy); g.rotate(lean); g.scale(s, s);
    g.fillStyle = 'rgba(0,0,0,.5)'; g.beginPath(); g.ellipse(0, 6, 118, 16, 0, 0, TAU); g.fill();
    box(-100, -34, 40, 42, 8, '#07070d'); box(60, -34, 40, 42, 8, '#07070d');
    poly([[-66, -98], [66, -98], [92, -56], [-92, -56]], '#0c1220'); poly([[-58, -92], [58, -92], [78, -60], [-78, -60]], grad(0, -92, 0, -60, [0, '#6d86b8'], [1, '#18233c']));
    box(-108, -62, 216, 50, 14, color); box(-108, -36, 216, 26, 10, 'rgba(0,0,0,.35)'); box(-96, -56, 60, 13, 6, '#ff2d4a'); box(36, -56, 60, 13, 6, '#ff2d4a');
    poly([[-112, -112], [112, -112], [104, -102], [-104, -102]], color); g.fillStyle = '#0c1220'; g.fillRect(-72, -104, 8, 42); g.fillRect(64, -104, 8, 42);
    if (me) for (const e of [-34, 34]) { glow(e, -8, 60 + 16 * Math.sin(t * TAU * 5 + e), '#46c8ff', 1); box(e - 12, -20, 24, 12, 5, '#dff7ff'); }
    g.restore(); glow(x - 66 * s, yy - 50 * s, 60 * s, '#ff2d4a', .8); glow(x + 66 * s, yy - 50 * s, 60 * s, '#ff2d4a', .8); };
  const rivals = [[.66, .5, 0], [.44, -.5, 1.7]]; for (const [z0, off, ph] of rivals) { const z = z0 + .1 * Math.sin(t * TAU / LOOP * 2 + ph), yy = y(z); car(cx + bend(z) + half(yy) * off, yy, half(yy) / 560, p.other, 0); }
  car(cx + 60 * U * Math.sin(t * TAU / LOOP + .6), H - 62 * U, 1.02 * U, p.car, .05 * Math.cos(t * TAU / LOOP + .6), true);
  for (let i = 0; i < 22; i++) { const a = rnd(i) * TAU, k = mod(rnd(i + 40) + t, 1), r0 = (150 + 700 * k) * U; g.strokeStyle = `rgba(255,255,255,${.28 * k})`; g.lineWidth = 2 * U;
    g.beginPath(); g.moveTo(cx + Math.cos(a) * r0 * 1.5, hz + Math.sin(a) * r0); g.lineTo(cx + Math.cos(a) * (r0 + 60 * U * k) * 1.5, hz + Math.sin(a) * (r0 + 60 * U * k)); g.stroke(); }
  hud(t, p.line, 12400);
}

const FOREST = [
  {sky: ['#1b2a6b', '#6b59c9', '#ffb3a7'], far: ['#5a56b5', '#3f3f94', '#292c6c'], moon: '#fff1cf', grass: '#4fe08b', dirt: '#3a2352', dirt2: '#2a183f', leaf: '#1f7a6b', hero: '#ffb020', foe: '#ff5d7a'},
  {sky: ['#0d4a6b', '#38a3a5', '#ffe6a3'], far: ['#58b3a0', '#2f8a86', '#1b5f68'], moon: '#fffbe0', grass: '#b8e04f', dirt: '#6b3f2a', dirt2: '#4c2b1d', leaf: '#1d6f4e', hero: '#ff6b57', foe: '#9d6bff'}];
function forest(t, p) {
  const TILE = 64 * U, SPAN = 24 * TILE, cam = t / LOOP * SPAN, floor = W > H ? H - 150 * U : H * .62;
  g.fillStyle = grad(0, 0, 0, floor, [0, p.sky[0]], [.55, p.sky[1]], [1, p.sky[2]]); g.fillRect(0, 0, W, H);
  glow(W * .7, H * .27, 260 * U, p.moon, .5); g.fillStyle = p.moon; g.beginPath(); g.arc(W * .7, H * .27, 62 * U, 0, TAU); g.fill();
  for (let i = 0; i < 7; i++) { const x = mod(rnd(i) * W * 1.4 - t / LOOP * W * 1.4 * (i % 2 ? 1 : 1), W * 1.4) - W * .2, y = (70 + 190 * rnd(i + 5)) * U; g.fillStyle = 'rgba(255,255,255,.4)';
    g.beginPath(); for (const [dx, r] of [[-46, 24], [-12, 36], [28, 30], [58, 18]]) { g.moveTo(x + (dx + r) * U, y); g.arc(x + dx * U, y, r * U, 0, TAU); } g.rect(x - 46 * U, y, 104 * U, 20 * U); g.fill(); }
  p.far.forEach((color, k) => { const n = 12, step = SPAN / 2 / n * (k + 1), off = t / LOOP * step * n * 1; g.fillStyle = color; g.beginPath(); g.moveTo(0, H);
    for (let x = 0; x <= W + 8; x += 8) { const q = (x + off) / (step * n) * TAU; g.lineTo(x, floor - (190 - 58 * k) * U - (46 * Math.sin(q * 3 + k) + 26 * Math.sin(q * 7 + k * 2) + 10 * Math.sin(q * 17)) * U); }
    g.lineTo(W, H); g.fill(); });
  const at = (wx) => mod(wx * TILE - cam + 4 * TILE, SPAN) - 4 * TILE;
  for (let i = 0; i < 12; i++) { const x = at(i * 2 + rnd(i)), s = (.75 + .5 * rnd(i + 3)) * U; if (x > W + 100 * U) continue; box(x - 9 * s, floor - 90 * s, 18 * s, 92 * s, 4 * s, p.dirt2);
    for (let q = 0; q < 3; q++) poly([[x - (78 - 16 * q) * s, floor - (62 + 52 * q) * s], [x + (78 - 16 * q) * s, floor - (62 + 52 * q) * s], [x, floor - (165 + 52 * q) * s]], q % 2 ? p.leaf : p.far[2]); }
  const block = (x, y, w, h) => { box(x, y, w, h, 10 * U, grad(0, y, 0, y + h, [0, p.dirt], [1, p.dirt2])); box(x, y, w, 18 * U, 9 * U, p.grass); g.fillStyle = 'rgba(255,255,255,.3)'; g.fillRect(x + 8 * U, y + 3 * U, w - 16 * U, 3 * U); };
  for (let i = 0; i < 24; i++) { const x = at(i); if (x > W) continue; g.fillStyle = i % 2 ? p.dirt : p.dirt2; g.fillRect(x, floor, TILE + 1, H - floor); box(x + 14 * U, floor + (44 + 50 * rnd(i)) * U, 22 * U, 12 * U, 6 * U, 'rgba(255,255,255,.08)'); g.fillStyle = p.grass; g.fillRect(x - 1, floor, TILE + 2, 20 * U);
    for (let q = 0; q < 4; q++) poly([[x + q * 16 * U, floor + 19 * U], [x + (q * 16 + 16) * U, floor + 19 * U], [x + (q * 16 + 8) * U, floor + 32 * U]], p.grass); }
  for (const [wx, up, len] of [[3, 150, 3], [8, 235, 3], [13, 160, 4], [19, 220, 3]]) { const x = at(wx); if (x < W + TILE) { block(x, floor - up * U, len * TILE, 40 * U);
    for (let q = 0; q < len; q++) { const cx = x + (q + .5) * TILE, cy = floor - (up + 44) * U + 5 * U * Math.sin(t * TAU + q), w = Math.abs(Math.cos(t * TAU * .75 + q * .5)) * 15 * U + 2 * U; glow(cx, cy, 44 * U, '#ffd447', .6); g.fillStyle = '#ffd447'; g.beginPath(); g.ellipse(cx, cy, w, 17 * U, 0, 0, TAU); g.fill(); g.fillStyle = '#fff3b8'; g.beginPath(); g.ellipse(cx, cy, w * .5, 10 * U, 0, 0, TAU); g.fill(); } } }
  for (const wx of [6.5, 16, 22]) { const x = at(wx), sq = 1 + .12 * Math.sin(t * TAU * 1.5 + wx); if (x > W + TILE) continue; g.fillStyle = p.foe; g.beginPath(); g.ellipse(x, floor - 22 * U * sq, 34 * U / sq, 26 * U * sq, 0, Math.PI, 0); g.lineTo(x + 34 * U, floor); g.lineTo(x - 34 * U, floor); g.fill();
    for (const d of [-11, 11]) { box(x + d * U - 6 * U, floor - 32 * U, 12 * U, 14 * U, 6 * U, '#fff'); box(x + d * U - 5 * U, floor - 27 * U, 6 * U, 8 * U, 3 * U, '#171026'); } }
  const jump = Math.max(0, Math.sin(t * TAU / 2)) ** .8, hx = W / 2 - 20 * U, hy = floor - 6 * U - jump * 205 * U, run = t * TAU * 2.5;
  for (let i = 1; i < 6; i++) { g.globalAlpha = .13 * (6 - i) / 5; const j = Math.max(0, Math.sin((t - i * .035) * TAU / 2)) ** .8; box(hx - (28 + i * 22) * U, floor - (76 + j * 205) * U, 56 * U, 64 * U, 16 * U, p.hero); } g.globalAlpha = 1;
  g.fillStyle = 'rgba(0,0,0,.28)'; g.beginPath(); g.ellipse(hx, floor + 4 * U, (38 - 16 * jump) * U, 7 * U, 0, 0, TAU); g.fill();
  g.save(); g.translate(hx, hy); g.scale(U, U); g.rotate(jump ? -.1 : .04 * Math.sin(run)); for (const s of [-1, 1]) box(s * 13 - 8 + (jump ? s * 6 : 12 * Math.sin(run) * s), -20, 16, 24, 7, '#1c1730');
  poly([[-24, -62], [-66 - 8 * Math.sin(run), -52 + 6 * Math.sin(run * .7)], [-60, -34], [-22, -38]], '#ff3d6e'); box(-28, -78, 56, 62, 17, p.hero); box(-20, -66, 48, 26, 11, '#171026'); box(2, -60, 8, 14, 4, '#7df9ff'); box(16, -60, 8, 14, 4, '#7df9ff'); g.restore();
  glow(hx + 10 * U, hy - 52 * U, 60 * U, '#7df9ff', .35);
  for (let i = 0; i < 26; i++) { const x = mod(rnd(i) * W - t / LOOP * W, W), y = mod(rnd(i + 70) * H * .8 + 20 * U * Math.sin(t * TAU / 4 + i), H * .8); glow(x, y, 12 * U, '#fff6b0', .5 + .5 * Math.sin(t * TAU / 2 + i)); }
  hud(t, p.grass, 3150);
}

const SPACE = [
  {bg: ['#050716', '#141a4a'], neb: ['#6b2bff', '#0fb5ff'], planet: ['#ffcf8a', '#e2574c', '#3a1138'], ring: '#ffd9a8', ship: '#e9f1ff', trim: '#22d3ee', shot: '#5ef2ff', foe: '#ff4d6d'},
  {bg: ['#0a0612', '#3a0f3c'], neb: ['#ff3d81', '#ff9f1c'], planet: ['#a9ffe6', '#1fa39a', '#07283a'], ring: '#b9fff0', ship: '#fff0e3', trim: '#ffb020', shot: '#ffe066', foe: '#9d6bff'}];
function space(t, p) {
  g.fillStyle = grad(0, 0, W, H, [0, p.bg[0]], [1, p.bg[1]]); g.fillRect(0, 0, W, H);
  glow(W * .25, H * .35, 520 * U, p.neb[0], .5); glow(W * .72, H * .7, 560 * U, p.neb[1], .32); glow(W * .5, H * .05, 380 * U, p.neb[0], .3);
  for (let i = 0; i < 230; i++) { const k = 1 + (i % 3), y = mod(rnd(i + 500) * H + t / LOOP * H * k, H); g.globalAlpha = .3 + .6 * rnd(i + 90); g.fillStyle = '#fff'; g.fillRect(rnd(i) * W, y, (1 + k * .5) * U, (1 + k * 1.6) * U); } g.globalAlpha = 1;
  const px = W * .5 + 175 * U, py = H * .3, pr = 118 * U; glow(px, py, pr * 1.9, p.planet[1], .5);
  const ring = (a, b) => { g.strokeStyle = p.ring; g.globalAlpha = .75; g.lineWidth = 11 * U; g.beginPath(); g.ellipse(px, py, pr * 1.75, pr * .42, -.35, a, b); g.stroke(); g.lineWidth = 4 * U; g.globalAlpha = .4; g.beginPath(); g.ellipse(px, py, pr * 1.95, pr * .5, -.35, a, b); g.stroke(); g.globalAlpha = 1; };
  ring(Math.PI, TAU); const f = g.createRadialGradient(px - pr * .45, py - pr * .45, pr * .1, px, py, pr * 1.15); f.addColorStop(0, p.planet[0]); f.addColorStop(.5, p.planet[1]); f.addColorStop(1, p.planet[2]);
  g.save(); g.beginPath(); g.arc(px, py, pr, 0, TAU); g.clip(); g.fillStyle = f; g.fillRect(px - pr, py - pr, pr * 2, pr * 2); g.globalAlpha = .16; g.fillStyle = '#fff'; g.translate(px, py); g.rotate(-.35); for (const [y, h] of [[-62, 12], [-20, 20], [34, 9], [62, 16]]) g.fillRect(-pr, y * U, pr * 2, h * U); g.restore(); ring(0, Math.PI);
  const sx = W / 2 + 120 * U * Math.sin(t * TAU / 4), sy = H - 150 * U + 12 * U * Math.sin(t * TAU / 2);
  const foes = [0, 1, 2, 3, 4].map(i => { const q = mod(t + i * 1.6, LOOP) / LOOP; return [W / 2 + (i - 2) * 96 * U + 60 * U * Math.sin(q * TAU + i), -60 * U + q * (H * .8), q, i]; });
  for (let i = 0; i < 12; i++) { const k = mod(t * 1.5 + i / 12, 1), t0 = t - k / 1.5, x = W / 2 + 120 * U * Math.sin(t0 * TAU / 4) + (i % 2 ? 30 : -30) * U, y = sy - 60 * U - k * H * .85; glow(x, y, 34 * U, p.shot, .9); box(x - 3 * U, y - 20 * U, 6 * U, 40 * U, 3 * U, '#fff'); }
  for (const [x, y, q, i] of foes) { const dead = .52 + .06 * i;
    if (q < dead) { g.save(); g.translate(x, y); g.scale(U, U); g.rotate(.2 * Math.sin(t * TAU / 2 + i)); poly([[0, 34], [-20, -8], [-52, -22], [-34, -34], [0, -24], [34, -34], [52, -22], [20, -8]], p.foe); poly([[0, 22], [-11, -6], [0, -16], [11, -6]], '#1a0d22'); g.restore(); glow(x, y - 30 * U, 40 * U, p.foe, .8); }
    else if (q < dead + .09) { const e = (q - dead) / .09; glow(x, y, (60 + 130 * e) * U, '#ffb347', 1.2 * (1 - e)); glow(x, y, (30 + 60 * e) * U, '#fff', 1 - e); g.strokeStyle = `rgba(255,220,160,${1 - e})`; g.lineWidth = 5 * U * (1 - e) + 1; g.beginPath(); g.arc(x, y, (20 + 100 * e) * U, 0, TAU); g.stroke();
      for (let k = 0; k < 14; k++) { const a = k / 14 * TAU + i, r = (20 + 120 * e * (.6 + rnd(k))) * U; box(x + Math.cos(a) * r - 4 * U, y + Math.sin(a) * r - 4 * U, 8 * U * (1 - e) + 1, 8 * U * (1 - e) + 1, 2 * U, '#ffd27a'); } } }
  g.save(); g.translate(sx, sy); g.scale(U * 1.15, U * 1.15); g.rotate(.22 * Math.cos(t * TAU / 4)); const fl = 34 + 12 * Math.sin(t * TAU * 6);
  for (const e of [-16, 16]) { glow(e, 50, 46 + fl * .5, p.trim, 1); poly([[e - 8, 38], [e + 8, 38], [e, 44 + fl]], '#fff'); }
  poly([[-14, 4], [-78, 42], [-72, 52], [-14, 36]], '#8fa3c7'); poly([[14, 4], [78, 42], [72, 52], [14, 36]], '#8fa3c7'); poly([[-60, 34], [-78, 42], [-72, 52], [-52, 46]], p.trim); poly([[60, 34], [78, 42], [72, 52], [52, 46]], p.trim);
  poly([[0, -72], [-20, -8], [-24, 40], [24, 40], [20, -8]], p.ship); poly([[0, -72], [20, -8], [24, 40], [0, 40]], 'rgba(20,30,70,.22)'); poly([[0, -40], [-9, -12], [0, 6], [9, -12]], '#12305e'); poly([[0, -36], [-5, -14], [0, -6]], '#7fd6ff'); g.restore();
  hud(t, p.trim, 48200);
}

// The data video in the outputs: a bar race
function race(t) {
  g.fillStyle = grad(0, 0, 0, H, [0, '#10151f'], [1, '#0a0d13']); g.fillRect(0, 0, W, H); g.textBaseline = 'middle'; g.textAlign = 'left';
  g.fillStyle = '#fff'; g.font = `700 ${46 * U}px "Segoe UI", sans-serif`; g.fillText('Fruit harvest', 60 * U, 62 * U);
  const rows = [['Oranges', '#ffb020', .9, .3], ['Grapes', '#b86bff', .7, 1.1], ['Apples', '#ff5d7a', .8, 2], ['Bananas', '#ffe066', .6, 3.1], ['Cherries', '#ff4d9d', .42, 4], ['Pears', '#7be07f', .34, 5]]
    .map(([name, color, v, ph]) => [name, color, v + .1 * Math.sin(t * TAU / LOOP + ph)]).sort((a, b) => b[2] - a[2]);
  rows.forEach(([name, color, v], i) => { const y = (128 + i * 92) * U, w = v * (W - 330 * U); box(210 * U, y, w, 66 * U, 12 * U, color); g.font = `600 ${30 * U}px "Segoe UI", sans-serif`; g.textAlign = 'right';
    g.fillStyle = '#cbd3e1'; g.fillText(name, 192 * U, y + 34 * U); g.fillStyle = '#10151f'; g.fillText(Math.round(v * 900), 192 * U + w, y + 34 * U); });
}

const GAMES = [drive, forest, space], LOOKS = [DRIVE, FOREST, SPACE];
window.setup = (w, h) => { c.width = W = w; c.height = H = h; U = Math.min(w, h) / 720; };
window.frame = (seed, t) => { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; if (seed === 'race') race(t); else GAMES[seed % 3](t, LOOKS[seed % 3][Math.floor(seed / 3) % 2]);
  const v = g.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .45, W / 2, H / 2, Math.max(W, H) * .72); v.addColorStop(0, 'transparent'); v.addColorStop(1, 'rgba(0,0,0,.45)'); g.fillStyle = v; g.fillRect(0, 0, W, H); };
window.frames = (seed, times) => times.map(t => { frame(seed, t); return c.toDataURL('image/jpeg', .92).slice(23); });
</script>"""


class Painter:
    """`with Painter(ffmpeg) as painter: painter.clip(path, size="1280x720", seconds=8, seed=0)`"""

    def __init__(self, ffmpeg):
        self.ffmpeg = ffmpeg

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        os.makedirs(CACHE, exist_ok=True)
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel="msedge", headless=True)
        self.page = self.browser.new_page()
        self.page.set_content(PAGE)
        return self

    def __exit__(self, *_error):
        self.browser.close()
        self.playwright.stop()

    def picture(self, path, size="1280x720", seed=0, at=2.5):
        """One frame as a JPEG."""
        self.page.evaluate("([w, h]) => setup(w, h)", [int(n) for n in size.split("x")])
        with open(path, "wb") as f:
            f.write(base64.b64decode(self.page.evaluate("([seed, t]) => frames(seed, [t])", [seed, at])[0]))

    def _loop(self, seed, size):
        """One LOOP of the scene as a video, drawn once for each scene and size."""
        version = hashlib.sha256(PAGE.encode()).hexdigest()[:12]
        path = os.path.join(CACHE, f"{seed}_{size}_{version}.mp4")
        if os.path.isfile(path):
            return path
        partial = f"{path}.{os.getpid()}.mp4"
        self.page.evaluate("([w, h]) => setup(w, h)", [int(n) for n in size.split("x")])
        encoder = subprocess.Popen([self.ffmpeg, "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-",
                                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", partial], stdin=subprocess.PIPE)
        total = FPS * LOOP
        for start in range(0, total, FPS):
            for data in self.page.evaluate("([seed, times]) => frames(seed, times)", [seed, [n / FPS for n in range(start, start + FPS)]]):
                encoder.stdin.write(base64.b64decode(data))
        encoder.stdin.close()
        if encoder.wait(timeout=120):
            raise RuntimeError(f"FFmpeg could not make the sample clip {seed}")
        os.replace(partial, path)
        return path

    def clip(self, path, size="1280x720", seconds=8, seed=0):
        """A clip with sound: H.264 + AAC, so the live player in the browser can play it."""
        pitch = 7 if seed == "race" else seed
        note = 110 * 2 ** ((pitch * 5 % 12) / 12)
        beat = f"0.5*sin(2*PI*{note:.2f}*t)*exp(-6*mod(t,0.5))+0.22*sin(2*PI*{note * 3:.2f}*t)*exp(-9*mod(t+0.25,0.5))*(0.4+0.6*abs(sin(PI*t/4)))"
        subprocess.run([self.ffmpeg, "-v", "error", "-y", "-stream_loop", "-1", "-i", self._loop(seed, size),
                        "-f", "lavfi", "-i", f"aevalsrc='{beat}':s=44100", "-t", str(seconds), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True, timeout=180)
