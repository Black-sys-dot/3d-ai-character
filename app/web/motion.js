// How she moves. Knows nothing about the 3D model: it turns time and events into a
// small set of pose values, and whatever draws her applies them.
//
// Smoothness comes from one rule: nothing is ever set directly. Every value is a
// spring chasing a target, so actions can interrupt each other at any moment
// without a jump, and the result is the same at any frame rate.

const TAU = Math.PI * 2;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const ease = t => t * t * t * (t * (t * 6 - 15) + 10);           // zero speed and acceleration at both ends

// name: [resting value, frequency in Hz (higher = snappier), damping (1 = no overshoot)]
const CHANNELS = {
  headYaw: [0, 1.1, .92], headPitch: [0, 1.1, .92], headRoll: [0, .9, .85],      // radians
  gazeX: [0, 4.5, 1], gazeY: [0, 4.5, 1],                                          // -1..1 in her head: only what a move or action asks of her eyes
  aimX: [0, 6.5, 1], aimY: [0, 6.5, 1],                                            // radians in the room: the spot she looks at by herself. Her eyes hold it while her head comes after (her.js)
  turnX: [0, .95, 1], turnY: [0, .95, 1],                                          // the same spot as her head takes it up: later and softer
  mood: [1, 1.2, 1],                                                               // how much of MOOD shows
  free: [1, 3, 1],                                                                 // 1 her eyes are her own .. 0 a move leads them
  lids: [.72, 5, 1], lower: [0, 3.5, 1],                                           // 0 closed .. 1 wide
  brow: [0, 3, .95], frown: [0, 3, 1], smile: [.1, 2.6, 1], mouth: [0, 5, 1], puff: [0, 2.2, 1], blush: [.4, 1, 1],
  chest: [0, 1.4, .9], sway: [0, .7, .9], lean: [0, .8, .85], bounce: [0, 2.4, .55],
  armR: [0, 1.5, .85], armL: [0, 1.5, .85], wave: [0, 2, 1],                       // 0 at her side .. 1 raised
  ringSpeed: [0, 1, 1],                                                            // turns per second
};

class Spring {
  constructor([rest, hz, damping]) { this.x = this.rest = this.target = rest; this.v = 0; this.w = TAU * hz; this.z = damping; }
  // Exact solution of a damped spring, so long frames can't make it explode.
  step(dt) {
    const { w, z } = this, d = this.x - this.target;
    if (z >= .9999) {
      const c = this.v + w * d, e = Math.exp(-w * dt);
      this.x = this.target + (d + c * dt) * e; this.v = (this.v - w * c * dt) * e;
    } else {
      const wd = w * Math.sqrt(1 - z * z), e = Math.exp(-z * w * dt), c = Math.cos(wd * dt), s = Math.sin(wd * dt);
      const k = (this.v + z * w * d) / wd;
      this.x = this.target + e * (d * c + k * s);
      this.v = e * (this.v * c - (z * w * k + wd * d) * s);
    }
  }
}

// Slow wandering that never visibly repeats: a few sine waves with unrelated periods.
const drift = (t, seed) => (Math.sin(t * .37 + seed) + .6 * Math.sin(t * .83 + seed * 2.1) + .3 * Math.sin(t * 1.71 + seed * 3.7)) / 1.9;

// Actions are lists of [seconds, pose]: hold each pose until the next. Springs do the in-between.
export const ACTIONS = {
  greet: [[0, { brow: .8, lids: .9, smile: .3, headPitch: -.07, gazeX: 0, gazeY: 0 }], [.45, { armR: 1, wave: 1, smile: .55, brow: .5, headRoll: -.08, headPitch: -.05, lids: .80, lower: .2 }], [1.0, { armR: 1, wave: 1, smile: .56, brow: .4, headRoll: -.12, headPitch: .12, lids: .76, lower: .3 }], [1.25, { armR: 1, wave: 1, smile: .56, brow: .3, headRoll: -.12, lids: .74, lower: .3 }], [2.6, { armR: 1, wave: 0, smile: .5, headRoll: -.05, lower: .2 }], [3.4, { smile: .4 }], [4.4, {}]],      // the head-only mode's hi: she notices you, smiles, says hi with a nod
pat: [[0, { lids: .90, brow: .7, frown: 0, smile: 0, mouth: .12, blush: .7, gazeX: 0, gazeY: .35 }], [.55, { lids: .56, lower: .42, smile: .42, puff: .95, blush: 1, brow: .32, gazeX: 0, gazeY: .05 }], [1.9, { lids: .10, lower: .5, smile: .48, puff: 1, blush: 1, brow: .30, gazeX: 0, gazeY: 0 }], [2.7, { lids: .56, lower: .42, smile: .42, puff: .95, blush: 1, brow: .28, gazeX: 0, gazeY: 0 }], [3.7, {}]],
  poke: [[0, { lids: 1.05, brow: .8, mouth: .35, lean: -.05, headPitch: -.08 }], [.45, { lids: .72, frown: .65, brow: .1, smile: -.3, puff: 1.2, blush: 1, gazeX: 0, ringSpeed: .5 }], [2.2, {}]],
  annoyed: [[0, { lids: .92, lower: .15, frown: .85, brow: .35, smile: -.36, puff: 1.45, blush: 1, ringSpeed: 1.2, headPitch: .03, chest: .5 }],      // hmph: a breath in, face away with shut eyes, one peek, away again
    [.9, { lids: .03, frown: .85, brow: .3, smile: -.36, puff: 1.35, blush: 1, headYaw: .27, headPitch: -.065, headRoll: -.05 }], [2.3, { lids: .74, frown: .62, brow: .45, smile: -.34, puff: 1.25, blush: 1, headYaw: .23, headPitch: -.03, headRoll: -.07, gazeX: -.8 }],
    [3.6, { lids: .02, frown: .85, smile: -.36, puff: 1.5, blush: 1, headYaw: .32, headPitch: -.08, headRoll: -.03 }], [5.0, { lids: .86, frown: .75, brow: .3, smile: -.32, puff: 1.2, blush: 1, headPitch: .03 }], [5.8, {}]],
  yawn: [[0, { mouth: .9, lids: .1, brow: .6, headPitch: -.16, chest: .8, armL: .55 }], [1.7, { mouth: .2, lids: .3 }], [2.6, { lids: .4 }], [3.6, {}]],
  stretch: [[0, { armR: .9, armL: .9, chest: 1, headPitch: -.18, lids: .15, smile: .3 }], [2.2, { lids: .7, smile: .5 }], [3, {}]],
  lookAround: [[0, { headYaw: .38, gazeX: .8 }], [1.4, { headYaw: -.34, gazeX: -.8 }], [2.9, {}]],
  headTilt: [[0, { headRoll: .16, brow: .3, smile: .35 }], [2, {}]],
};
// How she looks when nothing else is going on: sulking, not angry. Open eyes that look at you, chin down, round pink cheeks and a small pout; hard V brows, heavy lids and drooping corners of the mouth read as hate: she drops it whenever she does something friendly.
export const MOOD = { frown: .80, brow: .30, smile: -.34, lids: .93, lower: .16, puff: 1.2, blush: 1, headPitch: .045, headRoll: .095 };
const CROSS = ['annoyed', 'headTilt'];      // actions that go with it
const IDLE = ['headTilt'];      // the half-body mode brings its own (moves.js)

const REST = 2.5;

export class Motion {
  // wish(goal): somebody else's wishes for this frame, e.g. a body move that wants her to look at her hand.
  constructor({ random = Math.random, idle = IDLE, wish = null } = {}) {
    this.random = random; this.idleActions = idle; this.wish = wish;
    this.t = 0;
    this.s = Object.fromEntries(Object.entries(CHANNELS).map(([k, v]) => [k, new Spring(v)]));
    this.action = null;
    this.pointer = null;          // where the mouse is, as angles from her eyes (radians, right and up), or null when it rests
    this.travel = 0; this.watch = 0; this.movedAt = -9; this.keen = 0; this.keenV = 0; this.led = 0; this.was = false; this.spot = [0, 0]; this.nextSpot = 0;      // what she looks at: see attend()
    this.sleepiness = 0;          // 0 awake .. 1 asleep
    this.blinkAt = 2; this.blinkT = -1; this.doubleBlink = false;
    this.nextIdle = 12;
    this.ring = 0; this.breathPhase = 0;
  }

  play(name) { if (ACTIONS[name]) { this.action = { name, t: 0 }; this.nextIdle = 9 + this.random() * 14; } }
  // Keeps an action going past its end. Only pat: its second and its last look are the same.
  stay(name) { if (this.action?.name !== name) this.action = { name, t: .7 }; else if (this.action.t > 3.4) this.action.t = .7; }
  // The mouse moved. A tremble of a pixel or two doesn't count, a real movement has her attention until it has rested for REST seconds.
  lookAt(x, y) {
    const { t } = this, far = this.pointer ? Math.hypot(x - this.pointer[0], y - this.pointer[1]) : 0; this.pointer = [x, y]; if (t - this.movedAt > .6) this.travel = 0; this.travel += far;
    if (far > 0) this.movedAt = t; this.anchor ??= [x, y]; if (Math.hypot(x - this.anchor[0], y - this.anchor[1]) > (this.follows ? .006 : .020)) { this.watch = t + REST; this.anchor = [x, y]; }
  }
  get follows() { return !!this.pointer && this.t < this.watch; }
  // What she looks at. A moving mouse: that, all the time. Otherwise mostly you, sometimes something else.
  attend(dt) {
    const { t } = this, r = () => this.random(), on = this.follows, to = (x, y, stay) => { const far = Math.hypot(x - this.spot[0], y - this.spot[1]); this.spot = [clamp(x, -.62, .62), clamp(y, -.34, .30)]; this.nextSpot = t + stay; if (far > .30 && this.blinkT < 0 && r() < .6) this.blinkAt = Math.min(this.blinkAt, t + .03); };      // people blink when they look somewhere else
    { const w = 5, d = this.keen - (on ? 1 : 0), c = this.keenV + w * d, e = Math.exp(-w * dt); this.keen = (on ? 1 : 0) + (d + c * dt) * e; this.keenV = (this.keenV - w * c * dt) * e; }      // 0 her own life .. 1 all eyes on the mouse
    if (t < this.led) return;                                 // somebody else says where she looks (tug.js)
    if (on) { const k = 1 - Math.exp(-dt * 16), soft = (v, m) => m * Math.tanh(v / m), x = soft(this.pointer[0], .64), y = this.pointer[1] < 0 ? soft(this.pointer[1], .36) : soft(this.pointer[1], .31); this.spot = [this.spot[0] + (x - this.spot[0]) * k, this.spot[1] + (y - this.spot[1]) * k]; this.nextIdle = Math.max(this.nextIdle, t + 2.5); this.was = true; return; }
    if (this.was) { this.was = false; this.travel = 0; this.nextSpot = t + r() * .4; }
    if (t < this.nextSpot) return;
    const n = r(), away = Math.hypot(...this.spot) > .12;
    if (away || n < .55) to((r() - .5) * .05, (r() - .5) * .035, 1.4 + r() * 2.8);                        // you
    else if (n < .85) to((r() - .5) * .24, (r() - .55) * .14, .5 + r() * 1.1);                             // a small look past you
    else to((r() < .5 ? -1 : 1) * (.26 + r() * .20), (r() - .6) * .20, .9 + r() * 1.5);                    // something at the side
  }
  lookAway() { this.pointer = null; }
  nudge(channel, speed) { this.s[channel].v += speed; }   // e.g. swaying when she's dragged

  update(dt) {
    dt = clamp(dt, 0, .1);
    this.t += dt;
    const { t, s } = this, goal = {};
    for (const k in s) goal[k] = s[k].rest;

    // Eyes first, then her head, then her shoulders (moves.js). For something near the eyes do it alone; the further away, the more her head joins in.
    this.attend(dt);
    const [ax, ay] = this.spot, part = (.62 + .13 * this.keen) * Math.hypot(ax, ay) / (Math.hypot(ax, ay) + .13), hx = s.turnX.x, hy = s.turnY.x;
    s.turnX.w = s.turnY.w = TAU * (.95 + .75 * this.keen);      // while she follows it her head comes along sooner
    goal.aimX = ax; goal.aimY = ay; goal.turnX = ax * part; goal.turnY = ay * part;
    goal.headYaw = hx + drift(t, 1) * .035 * (1 - .5 * this.keen);
    goal.headPitch = -hy * .8 + Math.min(.045, Math.abs(s.turnX.v) * .05) + drift(t, 4) * .022;      // a head turns in a shallow arc, not along a ruler
    goal.headRoll = drift(t, 7) * .030 - hx * .12;
    goal.lids += clamp(ay * .22, -.09, .05);                                                              // the lids go with the eyes
    goal.sway = drift(t, 11) * .020; goal.lean = hx * .03;

    for (const k in MOOD) goal[k] += (MOOD[k] - CHANNELS[k][0]) * s.mood.x;
    if (this.action && !CROSS.includes(this.action.name)) goal.mood = 0;

    // Sleepy: heavy lids, drooping head.
    const z = this.sleepiness;
    goal.lids -= z * .72; goal.headPitch += z * .20; goal.headRoll += z * .10;
    if (z > .5) { goal.aimX *= 1 - z; goal.aimY = -.12 * z; }

    // Little things she does when nothing else is going on.
    if (!this.action && t > this.nextIdle) this.play(this.idleActions[Math.floor(this.random() * this.idleActions.length)]);
    if (this.action) {
      const steps = ACTIONS[this.action.name]; this.action.t += dt;
      const step = steps.findLast(([at]) => at <= this.action.t);
      Object.assign(goal, step[1]); if ('gazeX' in step[1]) goal.free = 0;
      if (step === steps[steps.length - 1]) this.action = null;
    }
    this.wish?.(goal);
    for (const k in s) { s[k].target = goal[k]; s[k].step(dt); }

    // Breathing: in a little faster than out, slower when sleepy.
    this.breathPhase = (this.breathPhase + dt / (3.8 + z * 1.8)) % 1;
    const p = this.breathPhase, breath = p < .42 ? ease(p / .42) : 1 - ease((p - .42) / .58);

    // Blinks: quick down, slower up, sometimes twice, laid over whatever the lids are doing.
    if (this.blinkT < 0 && t > this.blinkAt) this.blinkT = 0;
    let shut = 0;
    if (this.blinkT >= 0) {
      this.blinkT += dt;
      const down = .075, hold = .035, up = .17, b = this.blinkT;
      shut = b < down ? ease(b / down) : b < down + hold ? 1 : b < down + hold + up ? 1 - ease((b - down - hold) / up) : 0;
      if (b >= down + hold + up) {
        this.blinkT = -1; this.doubleBlink = !this.doubleBlink && this.random() < .16;
        this.blinkAt = t + (this.doubleBlink ? .09 : 1.8 + this.random() * 4.2);
      }
    }
    this.ring = (this.ring + dt * TAU * s.ringSpeed.x) % TAU;

    const pose = Object.fromEntries(Object.entries(s).map(([k, v]) => [k, v.x]));
    pose.lids = Math.max(0, pose.lids) * (1 - shut);
    pose.breath = breath; pose.ring = this.ring;
    pose.waveAngle = Math.sin(t * TAU * 1.9) * s.wave.x * .42;
    return pose;
  }
}

// One chain of points for hair or cloth. Verlet steps at a fixed rate, with the drawn
// position blended between steps, so it stays smooth on any screen.
export class Strand {
  constructor(points, { stiffness = .06, damping = .06, gravity = 1.2, rate = 120 } = {}) {
    this.rest = points.map(p => [...p]); this.now = points.map(p => [...p]); this.old = points.map(p => [...p]); this.drawn = points.map(p => [...p]);
    this.length = points.slice(1).map((p, i) => Math.hypot(...p.map((v, k) => v - points[i][k])));
    Object.assign(this, { stiffness, damping, gravity, h: 1 / rate, spare: 0 });
  }
  // pose(point) moves a rest point with the head or body it hangs from.
  update(dt, pose, collide) {
    this.spare += clamp(dt, 0, .1);
    const goal = this.rest.map(pose), n = goal.length;
    while (this.spare >= this.h) {
      this.spare -= this.h;
      for (let i = 1; i < n; i++) {
        const p = this.now[i], o = this.old[i], k = this.stiffness * (1 - .75 * i / n);
        for (let a = 0; a < 3; a++) {
          const v = (p[a] - o[a]) * (1 - this.damping); o[a] = p[a];
          p[a] += v + (goal[i][a] - p[a]) * k - (a === 1 ? this.gravity * this.h * this.h * i / n : 0);
        }
      }
      this.old[0] = [...this.now[0]]; this.now[0] = [...goal[0]];
      for (let pass = 0; pass < 4; pass++) for (let i = 1; i < n; i++) {
        const a = this.now[i - 1], b = this.now[i], d = b.map((v, k) => v - a[k]), len = Math.hypot(...d) || 1e-9;
        const fix = (len - this.length[i - 1]) / len, wa = i === 1 ? 0 : .5;
        for (let k = 0; k < 3; k++) { a[k] += d[k] * fix * wa; b[k] -= d[k] * fix * (1 - wa); }
        if (collide) this.now[i] = collide(b);
      }
    }
    const f = this.spare / this.h;
    this.drawn = this.now.map((p, i) => p.map((v, k) => this.old[i][k] + (v - this.old[i][k]) * f));
    return this.drawn;
  }
}
