// The half-body mode: her head (her.js) on her body (body.js), moved by moves.js. index.html and the test pages use this one scene.
import * as THREE from 'three';
import { loadHer } from './her.js';
import { loadBody } from './body.js';
import { Motion } from './motion.js';
import { Body } from './moves.js';
import { Tug } from './tug.js';
import { Pet } from './pet.js';
import { Hang } from './hang.js';
import { Voice } from './voice.js';

export const VIEW = { left: -1.30, right: 1.33, top: .74, bottom: -1.145 }, FAR = 7;      // what the window shows, in her units (41 cm)
const limit = (x, m) => m * Math.tanh(x / m);

export function halfCamera() {
  const { left, right, top, bottom } = VIEW, camera = new THREE.PerspectiveCamera(30, 1, 1, 20), x = (left + right) / 2, y = -.45, k = 1 / FAR; camera.position.set(x, y, FAR);      // looks straight ahead; the window is a part of its picture, so her head isn't seen from below
  camera.projectionMatrix.makePerspective((left - x) * k, (right - x) * k, (top - y) * k, (bottom - y) * k, 1, 20); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert(); camera.updateProjectionMatrix = () => {}; return camera;
}

export async function loadHalf(renderer, { random = Math.random, idle = true, sound = false } = {}) {
  const neck = await new THREE.TextureLoader().loadAsync(new URL('./neck.webp', import.meta.url).href); neck.colorSpace = THREE.SRGBColorSpace; neck.anisotropy = 8;
  const [her, body] = await Promise.all([loadHer(new URL('./her.glb', import.meta.url).href, { half: true }), loadBody(renderer, { neck })]), scene = new THREE.Scene(), top = new THREE.Group(); top.matrixAutoUpdate = false; top.add(her.root); scene.add(body.root, top);
  const moves = new Body({ random, idle }), motion = new Motion({ random, idle: ['headTilt'], wish: g => { moves.face(g); if (hang.busy) hang.face(g); if (tug.busy || tug.after < 2.2) tug.face(g); voice.face(g); } }), voice = new Voice({ random, sound }), tug = new Tug({ body, moves, motion, top }), pet = new Pet(body, body.head), drag = { x: 0, v: 0, a: 0 }, hang = new Hang(), camera = halfCamera(), straight = camera.projectionMatrix.clone(), wide = (VIEW.right - VIEW.left) / (VIEW.top - VIEW.bottom); const go = { x: 0, y: 0, s: [0, 0], v: [0, 0] }; let time = 0, again = 0, upAt = 0, taken = false; top.renderOrder = 0; scene.add(pet.mesh);
  moves.cue = what => { if (moves.own && voice.quiet < 50) return; voice.say(what, { polite: what === 'peek' }); };      // when she sulks by herself she is mostly silent about it
  return {
    scene, her, body, moves, motion, camera, hang, voice, here: () => true,
    // Head down from the top edge of the screen, or upright again (hang.js).
    flip(on, now) { pet.stop(); tug.release(); moves.home(.9); hang.set(on, now); if (now) body.rope.fresh = true; else voice.say(on ? 'down' : 'free', { wait: on ? .30 : 1.0 }); upAt = 11; },
    tug, pet,
    // Holding on to her (tug.js). x, y: where in the window, 0..1 from the left and the top; dx, dy: how far the hand has moved since, in parts of the window's height.
    grab(x, y) { [x, y] = hang.spot(x, y, wide); pet.stop(); taken = false; voice.say('pull', { wait: .12 }); return tug.grab(VIEW.left + (VIEW.right - VIEW.left) * x, VIEW.top - (VIEW.top - VIEW.bottom) * y); }, pull(dx, dy) { [dx, dy] = hang.way(dx, dy); const k = VIEW.top - VIEW.bottom; tug.pull(dx * k, -dy * k); }, release() { if (tug.held && tug.peak > .3 && tug.since > .5) voice.say('free', { wait: .35, after: true }); tug.release(); },
    play(name) { if (tug.held) return false; if (name === 'pat') { const more = pet.busy && pet.t < pet.end; pet.start(); if (more) return true; voice.say('pat', { wait: .7 }); } else if (name === 'greet') voice.say('hi', { wait: hang.on ? .3 : .5 }); else if (name === 'poke') voice.say('poke', { wait: .05 }); else if (name === 'annoyed' && hang.on) voice.say('hmph', { wait: .7 });
      if (name !== 'pat') pet.stop(); if (hang.on) { if (name === 'greet') { hang.wave = 0; return true; } return motion.play(name); } return moves.play(name, motion) || motion.play(name); },
    // Still stroking her head: hand, face and pose stay for as long as it goes on. False when nobody is patting her.
    stroke() { if (tug.held || !pet.busy || pet.t > pet.end) return false; pet.end = Math.max(pet.end, pet.t + 1.5); if (voice.quiet > 6.5) voice.say('pat', { polite: true }); if (pet.t > 1.8 && moves.t > again) { moves.play('patting'); again = moves.t + .5; } return true; },
    // Her window was dragged this many pixels right and down: she leans after it and her braid trails behind.
    dragged(dx, dy, tall) { [dx, dy] = hang.way(dx, dy); const k = (VIEW.top - VIEW.bottom) / tall; go.x += dx * k; go.y -= dy * k; },
    carried(speed) { drag.a += (Math.max(-1, Math.min(1, speed)) - drag.a) * .35; },      // pulled along: she leans after the hand and swings back
    update(dt) {
      time += dt; voice.step(dt); hang.step(dt); if (hang.busy) { moves.next = Math.max(moves.next, moves.t + 4); camera.projectionMatrix.copy(hang.picture(straight, wide)); } else camera.projectionMatrix.copy(straight); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert(); body.down(hang.down, hang.much); her.fall(hang.lock[0], hang.lock[1]);
      if (motion.follows) { moves.next = Math.max(moves.next, moves.t + 2.5); if (moves.own && moves.move && motion.travel > .25) moves.home(1.1); }      // the mouse moves: her own poses wait, one she began by herself ends softly
      if (pet.busy && pet.t < pet.end - .3) { motion.led = motion.t + .1; motion.spot = [0, 0]; if (pet.t > .7) motion.stay('pat'); } else if (pet.busy && pet.t > pet.end + .15 && motion.action?.name === 'pat') motion.action = null;      // face, pose and hand end together
      if (voice.now && !motion.follows && !tug.busy) { motion.led = motion.t + .1; motion.spot = [0, 0]; }      // she talks to you
      if (voice.busy) moves.next = Math.max(moves.next, moves.t + 2.5);
      if (tug.held && !taken && tug.since > 1.4 && Math.hypot(...go.s) > .8 && !voice.busy) { taken = true; voice.say('away'); }      // dragged across the screen
      if (hang.on && !tug.busy && !pet.busy && voice.quiet > upAt && this.here()) { if (voice.say('up', { polite: true })) upAt = Math.min(240, upAt * 1.8 + 4); }      // forgotten up there
      voice.alone(dt, this.here() && !hang.busy && !tug.busy && !pet.busy && (!moves.move || moves.own && moves.move.name === 'fold') && !motion.action);
      const f = voice.lips(motion.update(dt)), c = moves.update(dt, f, { sleepy: motion.sleepiness }), h = Math.min(dt, 1 / 30); drag.a *= Math.exp(-h * 5); for (let k = 0; k < 6; k++) { drag.v += (60 * (drag.a - drag.x) - 9 * drag.v) * h / 6; drag.x += drag.v * h / 6; }
      { const now = [go.x / dt, go.y / dt], w = 13; go.x = go.y = 0; for (let i = 0; i < 2; i++) { const d = go.s[i] - now[i], q = go.v[i] + w * d, e = Math.exp(-w * h); go.s[i] = now[i] + (d + q * h) * e; go.v[i] = (go.v[i] - w * q * h) * e; const a = go.v[i] * .9 + go.s[i] * 2.2; body.rope.wind[i] = -14 * Math.tanh(a / 14); } const v = Math.tanh(go.s[0] / 2.2); c.side += v * .10; c.hipX -= v * .02; c.head.roll += v * .05; c.twist += v * .05; }      // speed drags at her, a jerk throws her braid back
      c.side += drag.x * .10; c.hipX -= drag.x * .02; c.head.roll += drag.x * .05; for (const [s, m] of [['L', 1], ['R', -1]]) c[s].out -= drag.x * m * .06;
      hang.apply(c); pet.step(dt); pet.apply(c); tug.step(dt); if (tug.busy || tug.after < 2.2) tug.apply(c, h); body.tug(tug.busy ? tug.hand() : null, dt);
      body.touch.keep(c, h);      // whatever the move asks for, her arms never pass through each other or her body
      const face = { ...f, headYaw: f.headYaw + c.head.yaw, headPitch: f.headPitch + c.head.pitch, headRoll: f.headRoll + c.head.roll };
      tug.pose_ = { yaw: limit(face.headYaw, .30), pitch: limit(face.headPitch, .17), roll: limit(face.headRoll, .14) }; body.pose(c, dt, { ...tug.pose_, breath: f.breath }); body.chest(top.matrix); top.matrixWorldNeedsUpdate = true;
      const e = top.matrix.elements; her.tug(tug.busy ? tug.stretch() : null); pet.draw(p => tug.world(p), her); her.pose(face, dt, time, [Math.atan2(e[8], e[10]), -Math.asin(Math.max(-1, Math.min(1, e[9])))]); return f;
    },
  };
}
