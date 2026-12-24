// Her voice. The lines are recorded (voice/lines.py, tools/voice/cut.py); lines.json holds for each of them how far her lips are open and how round they are, 60 times a second.
// She speaks when something happens to her, and now and then by herself. Her lips follow the clock of the sound itself, her face follows what she says.
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };

export const GROUPS = {
  hi: ['hi1', 'hi2', 'hi3', 'hi4'], pat: ['pat1', 'pat2', 'pat3', 'pat4'], hmph: ['hmph1', 'hmph2', 'hmph3', 'hmph4'], peek: ['peek1', 'peek2'], poke: ['poke1', 'poke2', 'poke3'],
  pull: ['pull1', 'pull2'], away: ['pull3'], free: ['free1', 'free2'], down: ['down1', 'down2', 'down3', 'down4'], up: ['up1', 'up2', 'up3'],
  idle: ['idle1', 'idle2', 'idle3', 'idle4', 'idle5', 'idle6', 'idle7', 'idle8', 'idle9', 'idle10', 'idle11'], late: ['late1', 'late2'],
};
// Faces, in the values of motion.js.
const F = {
  happy: { smile: .32, brow: .50, frown: 0, lids: .86, lower: .24, puff: .7, blush: 1 }, soft: { smile: .26, brow: .38, frown: 0, lids: .72, lower: .30, puff: .7, blush: 1 }, tease: { smile: .30, brow: .22, frown: .12, lids: .66, lower: .34, puff: .6, blush: .9, headRoll: -.09 },
  shy: { smile: .06, brow: .50, frown: .18, lids: .70, lower: .20, puff: .9, blush: 1, gazeX: -.60, gazeY: -.35 }, shyly: { smile: .16, brow: .52, frown: .10, lids: .84, puff: .8, blush: 1, gazeX: 0, gazeY: 0 },
  scared: { smile: -.16, brow: 1, frown: .05, lids: 1.08, lower: 0, puff: .25, blush: 1 }, flustered: { smile: -.24, brow: .85, frown: .34, lids: 1.0, lower: .1, puff: .5, blush: 1 }, cross: { smile: -.32, brow: .44, frown: .74, lids: .96, lower: .16, puff: 1.1, blush: 1 },
  pout: { smile: -.36, brow: .36, frown: .72, lids: .88, lower: .16, puff: 1.2, blush: 1 }, huff: { smile: -.38, brow: .25, frown: .85, puff: 1.5, blush: 1 }, sad: { smile: -.26, brow: .72, frown: .16, lids: .78, lower: .12, puff: .8, blush: 1 },
  bored: { smile: -.20, brow: .30, frown: .10, lids: .50, lower: .05, puff: .5, headRoll: .11, gazeX: .35, gazeY: -.45 }, curious: { smile: .10, brow: .72, frown: 0, lids: .94, lower: .10, puff: .6, headRoll: .11 }, calm: { smile: .12, brow: .30, frown: 0, lids: .70, lower: .14, puff: .6, gazeX: .45, gazeY: .15 },
  dizzy: { smile: -.24, brow: .60, frown: .35, lids: .42, lower: .20, puff: .6, blush: 1 }, bliss: { smile: .28, brow: .34, frown: 0, lids: .08, lower: .46, puff: .9, blush: 1 }, relief: { smile: .02, brow: .60, frown: 0, lids: .10, puff: .5 }, doubt: { smile: -.20, brow: .30, frown: .50, lids: .60, lower: .25, puff: .8 }, sleepy: { smile: .10, brow: .40, frown: 0, lids: .46, lower: .15, puff: .5, headRoll: .08 },
};
// The face to each line: [at which word, face]. Lines said during a move leave to the move what they don't name.
const FACES = {
  hi1: [[0, F.happy]], hi2: [[0, F.happy], [2, F.tease]], hi3: [[0, F.soft], [1, F.shy], [6, F.shyly]], hi4: [[0, F.happy], [2, { ...F.tease, lids: .80, brow: .45 }]],
  pat1: [[0, { ...F.scared, smile: 0, frown: 0, lids: .98 }], [2, F.shy], [3, F.soft]], pat2: [[0, F.bliss], [1, F.tease]], pat3: [[0, F.bliss]], pat4: [[0, F.flustered], [3, F.shy], [4, F.bliss]],
  hmph1: [[0, F.huff]], hmph2: [[0, F.huff], [1, { ...F.huff, puff: .9 }]], hmph3: [[0, F.huff], [1, { ...F.huff, puff: .8 }]], hmph4: [[0, F.huff], [1, { ...F.sad, puff: 1 }]], peek1: [[0, F.doubt]], peek2: [[0, F.doubt]],
  poke1: [[0, F.flustered]], poke2: [[0, F.cross]], poke3: [[0, F.cross], [1, F.pout]], pull1: [[0, F.flustered], [1, F.cross]], pull2: [[0, { ...F.sad, frown: .6 }], [3, F.cross]], pull3: [[0, F.scared], [2, F.flustered]], free1: [[0, F.relief], [1, F.pout]], free2: [[0, F.cross], [3, F.pout]],
  down1: [[0, F.scared], [2, F.flustered], [4, F.cross]], down2: [[0, F.scared], [3, F.flustered], [4, F.cross]], down3: [[0, F.scared], [4, F.flustered]], down4: [[0, F.flustered], [1, F.cross]], up1: [[0, F.curious], [1, F.pout]], up2: [[0, F.dizzy]], up3: [[0, F.sad]],
  idle1: [[0, F.curious]], idle2: [[0, F.bored]], idle3: [[0, F.pout]], idle4: [[0, F.soft]], idle5: [[0, F.pout], [4, F.shy], [8, F.shyly]], idle6: [[0, F.doubt], [3, F.tease]], idle7: [[0, F.shyly], [1, F.soft]], idle8: [[0, { ...F.curious, gazeX: .5, gazeY: .6 }]], idle9: [[0, F.bliss]], idle10: [[0, F.pout], [2, F.tease]], idle11: [[0, F.calm]],
  late1: [[0, F.sleepy], [4, F.soft]], late2: [[0, F.sleepy], [2, F.soft]],
};
const LEAD = .035, WIDE = 1.45;      // lips are a little ahead of the sound; how far the widest sound opens her mouth

export class Voice {
  constructor({ random = Math.random, sound = false } = {}) {
    Object.assign(this, { random, sound, muted: false, ready: false, now: null, next: null, last: null, t: 0, quiet: 0, after: 9, open: 0, round: 0, beat: 0, beatV: 0, talk: 0, bags: {}, aloneAt: 45, buffers: {}, spoken: [] });
    this.loading = this.load().catch(e => console.warn('no voice: ' + e));
  }
  async load() {
    const url = n => new URL('./voice/' + n, import.meta.url).href, { rate, lines } = await (await fetch(url('lines.json'))).json(); this.rate = rate; this.lines = lines;
    if (this.sound) { const C = this.ctx = new AudioContext({ latencyHint: 'interactive' }); this.out = C.createGain(); this.out.gain.value = .85; this.out.connect(C.destination); this.asked = {}; this.fetch = n => this.asked[n] ??= (async () => { this.buffers[n] = await C.decodeAudioData(await (await fetch(url(n + '.ogg'))).arrayBuffer()); })().catch(e => { console.warn('no sound for ' + n + ': ' + e); this.buffers[n] = null; }); C.suspend(); }
    this.ready = true; if (this.sound) this.prepare();
  }
  // The recordings are unpacked one at a time in the background, so that starting her costs nothing; one she needs sooner comes at once.
  async prepare() { await new Promise(r => setTimeout(r, 4000)); for (const n in this.lines) { if (n in this.buffers) continue; await this.fetch(n); await new Promise(r => setTimeout(r, 120)); } }
  get busy() { return !!this.now || !!this.next; }
  // Every line of a group has its turn before one comes again, never the same twice in a row.
  pick(group) {
    if (this.lines?.[group]) return group; let bag = this.bags[group]; const all = GROUPS[group]; if (!all) return null;
    if (!bag?.length) { bag = this.bags[group] = [...all]; for (let i = bag.length - 1; i > 0; i--) { const j = Math.floor(this.random() * (i + 1)); [bag[i], bag[j]] = [bag[j], bag[i]]; } if (bag.length > 1 && bag.at(-1) === this.was?.[group]) bag.unshift(bag.pop()); }
    const n = bag.pop(); (this.was ??= {})[group] = n; return n;
  }
  // what: a group or one line. wait: seconds until she says it. polite: only when she isn't talking already.
  say(what, { wait = 0, polite = false, after = false } = {}) {      // after: lets her finish what she is saying first
    if (this.muted || !this.ready || polite && this.busy) return false; if (this.now?.group === what && this.now.at < .7) return false;      // clicking fast doesn't make her stutter
    const name = this.pick(what); if (!name) return false; if (this.now && !after) this.stop(); this.next = { name, group: what, wait, after }; if (this.sound) { this.fetch(name); this.ctx.resume(); } return true;
  }
  stop() { this.next = null; const n = this.now; if (!n) return; this.now = null; this.after = 0; if (n.gain) { const t = this.ctx.currentTime; n.gain.gain.setTargetAtTime(0, t, .018); n.source.stop(t + .12); } }
  mute(on) { this.muted = on; if (on) this.stop(); }
  begin({ name, group }) {
    const line = this.lines[name], now = this.now = { name, group, line, at: 0, id: (this.id = (this.id ?? 0) + 1) }; this.last = name; this.spoken.push(name); this.quiet = 0;
    if (this.sound) { const C = this.ctx; now.source = C.createBufferSource(); now.source.buffer = this.buffers[name]; now.gain = C.createGain(); now.source.connect(now.gain).connect(this.out); now.start = C.currentTime + .02; now.source.start(now.start); now.at = -.02; }
  }
  step(dt) {
    this.t += dt; this.after += dt; if (!this.now) this.quiet += dt;
    if (this.next && (this.next.wait -= dt) <= 0 && !(this.next.after && this.now) && (!this.sound || this.ctx.state === 'running' && this.next.name in this.buffers)) { const n = this.next; this.next = null; if (!this.sound || this.buffers[n.name]) this.begin(n); }
    let open = 0, round = 0, loud = 0; const n = this.now;
    if (n) {
      n.at += dt; if (this.sound) { const real = this.ctx.currentTime - n.start - Math.min(.25, this.ctx.outputLatency || this.ctx.baseLatency || .02), off = real - n.at; n.at += Math.abs(off) > .12 ? off : off * .12; }      // the sound's own clock, without its small steps
      const x = (n.at + LEAD) * this.rate, i = Math.floor(x), f = x - i, get = (a, k = 0) => a[k] ?? 0, L = n.line; if (i >= 0) { open = (get(L.open, i) * (1 - f) + get(L.open, i + 1) * f) / 100; round = (get(L.round, i) * (1 - f) + get(L.round, i + 1) * f) / 100; loud = get(L.loud, Math.floor(i / 3)) / 9; }
      if (n.at > n.line.long + .05) { this.now = null; this.after = 0; }
    } else if (this.sound && !this.next && this.after > 1.5 && this.ctx?.state === 'running') this.ctx.suspend();      // the sound card may sleep
    const k = 1 - Math.exp(-dt * 60); this.open += (open - this.open) * k; this.round += (round - this.round) * (1 - Math.exp(-dt * 40)); this.talk += ((n && n.at < n.line.long - .05 ? 1 : 0) - this.talk) * (1 - Math.exp(-dt * 9));
    { const w = 13, h = Math.min(dt, .05), to = clamp((loud - .55) / .45, 0, 1), d = this.beat - to, q = this.beatV + w * d, e = Math.exp(-w * h); this.beat = to + (d + q * h) * e; this.beatV = (this.beatV - w * q * h) * e; }      // the weight of what she says, softly
  }
  // Wishes for her face while she talks, and a moment longer. Called last, so what she says decides.
  face(goal) {
    if (this.now) this.mask = { keys: FACES[this.now.name], line: this.now.line, at: this.now.at }; const m = this.mask; if (!m?.keys) return; const u = this.now ? smooth(-.10, .16, this.now.at) : smooth(.95, .35, this.after); if (u < .001) { this.mask = null; return; }
    const at = this.now ? this.now.at + .14 : 99, key = m.keys.findLast(([w]) => at >= (w ? m.line.at[w] : -1))?.[1] ?? m.keys[0][1]; for (const k in key) goal[k] += (key[k] - goal[k]) * u; if ('gazeX' in key) goal.free = (goal.free ?? 1) * (1 - u);      // the face changes just before the word
  }
  // Her lips, after motion.js has made this frame's pose. Small nods and brows go with the loud words.
  lips(p) { const o = this.open * WIDE, t = this.talk, b = this.beat * t; if (t < .002 && o < .002) return p; p.mouth = Math.max(p.mouth * (1 - t), o); p.round = this.round; if (p.smile < 0) p.smile *= 1 - .40 * this.open * t; p.puff *= 1 - (.50 * Math.min(1, this.open * 2.2) + .12) * t; p.headPitch += .030 * b; p.brow += .16 * b; return p; }
  // By herself, once in a while: only when nothing else happens and somebody is there. hour: she notices when it is late.
  alone(dt, free, hour = new Date().getHours()) {
    if (!free || this.busy) return; if (this.quiet > this.aloneAt) { const late = hour >= 23 || hour < 5; if (this.say(late && this.random() < .35 ? 'late' : 'idle')) this.aloneAt = 75 + this.random() * 95; }
  }
}
