// Smoothness checks. Run: node --test tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { Motion, Strand, ACTIONS } from '../app/web/motion.js';

const seeded = (s = 9) => () => (s = s * 16807 % 2147483647) / 2147483647;
const SMOOTH = ['headYaw', 'headPitch', 'headRoll', 'sway', 'lean', 'chest', 'armR', 'armL', 'smile', 'brow'];
// Every action, started in the middle of the one before it, while the pointer jumps about.
function run(fps, seconds = 40) {
  const m = new Motion({ random: seeded() }), names = Object.keys(ACTIONS), out = [];
  let next = 0, i = 0;
  for (let f = 0; f < seconds * fps; f++) {
    const t = f / fps;
    if (t >= next) { m.play(names[i++ % names.length]); i % 3 ? m.lookAt(i % 2 ? 1 : -1, .5) : m.lookAway(); next += 1.1; }
    out.push(m.update(1 / fps));
  }
  return out;
}

test('values stay finite and in range', () => {
  for (const p of run(60)) for (const [k, v] of Object.entries(p)) assert.ok(Number.isFinite(v) && Math.abs(v) < 7, `${k}=${v}`);
});

test('no jumps, even when actions interrupt each other', () => {
  const fps = 60, frames = run(fps);
  for (const k of SMOOTH) {
    const v = frames.map(p => p[k]), range = Math.max(...v) - Math.min(...v);
    let step = 0; for (let i = 1; i < v.length; i++) step = Math.max(step, Math.abs(v[i] - v[i - 1]));
    assert.ok(step < range * .13, `${k} moved ${(step / range * 100).toFixed(1)}% of its range in one frame`);
  }
});

test('looks the same at 30, 60 and 144 fps', () => {
  const at = fps => { const m = new Motion({ random: seeded() }); m.play('greet'); let p; for (let f = 0; f < fps * 1.5; f++) p = m.update(1 / fps); return p; };
  const a = at(30), b = at(60), c = at(144);
  for (const k of ['armR', 'smile', 'headRoll', 'brow']) assert.ok(Math.abs(a[k] - c[k]) < .02 && Math.abs(b[k] - c[k]) < .02, `${k}: ${a[k]} ${b[k]} ${c[k]}`);
});

test('she blinks at a natural rate and fully closes', () => {
  const m = new Motion({ random: seeded() }); let blinks = 0, was = false, lowest = 1;
  for (let f = 0; f < 60 * 120; f++) { const l = m.update(1 / 60).lids; lowest = Math.min(lowest, l); if (l < .03 && !was) blinks++; was = l < .03; }
  assert.ok(lowest < .01); assert.ok(blinks > 18 && blinks < 60, `${blinks} blinks in 2 minutes`);
});

test('a braid follows a fast drag, keeps its length and settles', () => {
  const s = new Strand(Array.from({ length: 10 }, (_, i) => [0, -i * .1, 0])); let x = 0, jump = 0, prev;
  for (let f = 0; f < 600; f++) {
    if (f > 60 && f < 90) x += .05;
    const d = s.update(1 / 60, p => [p[0] + x, p[1], p[2]]);
    if (prev) jump = Math.max(jump, Math.hypot(...d[9].map((v, k) => v - prev[k])));
    prev = d.map(p => [...p])[9];
    for (let i = 1; i < 10; i++) assert.ok(Math.abs(Math.hypot(...d[i].map((v, k) => v - d[i - 1][k])) - .1) < .03);
  }
  assert.ok(jump < .15, `tip jumped ${jump}`); assert.ok(Math.abs(prev[0] - x) < .02, `tip rests ${prev[0] - x} away`);
});
