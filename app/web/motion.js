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
  gazeX: [0, 4.5, 1], gazeY: [0, 4.5, 1],                                          // -1..1, eyes lead the head
  lids: [.72, 5, 1], lower: [0, 3.5, 1],                                           // 0 closed .. 1 wide
  brow: [0, 3, .95], frown: [0, 3, 1], smile: [.1, 2.6, 1], mouth: [0, 5, 1], blush: [.4, 1, 1],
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
  greet: [[0, { armR: 1, wave: 1, smile: .9, brow: .5, headRoll: .12, lids: .85 }], [2.4, { armR: 1, wave: 0, smile: .8 }], [2.8, {}]],
  pat: [[0, { lids: .12, lower: .5, smile: .8, blush: 1, headPitch: .10, headRoll: .09 }], [1.6, { lids: .55, smile: .7, blush: .9 }], [2.6, {}]],
  poke: [[0, { lids: 1.05, brow: .8, mouth: .35, lean: -.05, headPitch: -.08 }], [.45, { lids: .45, frown: .8, brow: -.3, smile: -.4, gazeX: 0, ringSpeed: .5 }], [2.2, {}]],
  annoyed: [[0, { lids: .42, lower: .25, frown: 1, brow: -.4, smile: -.6, ringSpeed: 1.2, headPitch: .06 }], [3.2, {}]],
  yawn: [[0, { mouth: .9, lids: .1, brow: .6, headPitch: -.16, chest: .8, armL: .55 }], [1.7, { mouth: .2, lids: .3 }], [2.6, { lids: .4 }], [3.6, {}]],
  stretch: [[0, { armR: .9, armL: .9, chest: 1, headPitch: -.18, lids: .15, smile: .3 }], [2.2, { lids: .7, smile: .5 }], [3, {}]],
  lookAround: [[0, { headYaw: .38, gazeX: .8 }], [1.4, { headYaw: -.34, gazeX: -.8 }], [2.9, {}]],
  headTilt: [[0, { headRoll: .16, brow: .3, smile: .35 }], [2, {}]],
};
const IDLE = ['lookAround', 'headTilt', 'stretch'];

export class Motion {
  constructor({ random = Math.random } = {}) {
    this.random = random;
    this.t = 0;
    this.s = Object.fromEntries(Object.entries(CHANNELS).map(([k, v]) => [k, new Spring(v)]));
    this.action = null;
    this.pointer = null;          // -1..1 around her face, or null when it isn't near
    this.sleepiness = 0;          // 0 awake .. 1 asleep
    this.saccade = [0, 0]; this.nextSaccade = 1;
    this.blinkAt = 2; this.blinkT = -1; this.doubleBlink = false;
    this.nextIdle = 12;
    this.ring = 0; this.breathPhase = 0;
  }

  play(name) { if (ACTIONS[name]) { this.action = { name, t: 0 }; this.nextIdle = 9 + this.random() * 14; } }
  lookAt(x, y) { this.pointer = [clamp(x, -1, 1), clamp(y, -1, 1)]; }
  lookAway() { this.pointer = null; }
  nudge(channel, speed) { this.s[channel].v += speed; }   // e.g. swaying when she's dragged

  update(dt) {
    dt = clamp(dt, 0, .1);
    this.t += dt;
    const { t, s } = this, goal = {};
    for (const k in s) goal[k] = s[k].rest;

    // Where she looks: your pointer if it's close, otherwise small natural glances.
    if (t > this.nextSaccade) {
      this.saccade = [(this.random() - .5) * .5, (this.random() - .5) * .25];
      this.nextSaccade = t + .7 + this.random() * 2.6;
    }
    const [gx, gy] = this.pointer ?? this.saccade;
    goal.gazeX = gx + (this.pointer ? this.saccade[0] * .08 : 0); goal.gazeY = gy;
    goal.headYaw = gx * (this.pointer ? .42 : .10) + drift(t, 1) * .035;
    goal.headPitch = -gy * (this.pointer ? .24 : .05) + drift(t, 4) * .022;
    goal.headRoll = drift(t, 7) * .030 - gx * .04;
    goal.sway = drift(t, 11) * .020; goal.lean = gx * .015;

    // Sleepy: heavy lids, drooping head.
    const z = this.sleepiness;
    goal.lids -= z * .72; goal.headPitch += z * .20; goal.headRoll += z * .10;
    if (z > .5) { goal.gazeX *= 1 - z; goal.gazeY = -.4 * z; }

    // Little things she does when nothing else is going on.
    if (!this.action && t > this.nextIdle) this.play(z > .4 ? 'yawn' : IDLE[Math.floor(this.random() * IDLE.length)]);
    if (this.action) {
      const steps = ACTIONS[this.action.name]; this.action.t += dt;
      const step = steps.findLast(([at]) => at <= this.action.t);
      Object.assign(goal, step[1]);
      if (step === steps[steps.length - 1]) this.action = null;
    }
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
