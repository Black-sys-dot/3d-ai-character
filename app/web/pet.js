// The hand that strokes her head: your hand. It is the model's own hand, borrowed, and fades out behind the wrist. It glides down onto her hair, strokes from side to side, and she goes along with it.
// Measured on the user's GIF: the hand swings about a tenth of a face each way, her head follows a moment later with half of that, sinks a little under it, and her body stays still.
import * as THREE from 'three';
import { Rig, q, cross, unit } from './rig.js';

const smooth = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * x * (x * (x * 6 - 15) + 10); }, TAU = Math.PI * 2, BEAT = .92, LAND = .55, LONG = 3.3, OFF = .7, CROWN = .448, MID = .0138;

export class Pet {
  constructor(body, head) {
    const names = Object.keys(head.bones), rig = this.rig = new Rig(names, head.bones), skin = body.meshes.skin, g = skin.geometry.clone(), arm = this.arm = rig.arm.R, near = new Set(names.map((n, i) => /^(wrist|metacarpal\d|finger\d-\d|lowerarm0[12])\.R$/.test(n) ? i : -1)), A = g.getAttribute('boneA'), S = g.getAttribute('shareA'), I = skin.geometry.index.array, keep = [], mine = i => { let b = 0; for (let k = 1; k < 4; k++) if (S.array[i * 4 + k] > S.array[i * 4 + b]) b = k; return near.has(A.array[i * 4 + b]); };
    for (let t = 0; t < I.length; t += 3) if (mine(I[t]) && mine(I[t + 1]) && mine(I[t + 2])) keep.push(I[t], I[t + 1], I[t + 2]); g.setIndex(new THREE.BufferAttribute(new Uint32Array(keep), 1));
    this.bones = new THREE.DataTexture(new Float32Array(names.length * 8), names.length, 2, THREE.RGBAFormat, THREE.FloatType); this.show = { value: 0 }; const f = arm.f0, m = skin.material, none = () => [new THREE.Vector4(), new THREE.Vector4()];
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, uniforms: { ...m.uniforms, uBones: { value: this.bones }, uElbow: { value: none() }, uSink: { value: 0 }, uShow: this.show, uWrist: { value: new THREE.Vector4(...f, f[0] * arm.wr[0] + f[1] * arm.wr[1] + f[2] * arm.wr[2]) } }, vertexShader: m.vertexShader, fragmentShader: m.fragmentShader.replace('void main() {', 'uniform float uShow; uniform vec4 uWrist;\nvoid main() {').replace(/}\s*$/, '  colour.a *= uShow * smoothstep(-.20, -.045, dot(vAt, uWrist.xyz) - uWrist.w); }') })); this.mesh.frustumCulled = false; this.mesh.visible = false; this.mesh.renderOrder = 90; this.mesh.name = 'petting';
    this.t = 99; this.end = 0; this.on = 0; this.phase = 0; this.sway = 0; this.press = 0;
  }
  // Stroking on while it is there just keeps it there.
  start() { if (this.t < this.end - .1) this.end = Math.max(this.end, this.t + 2.2); else { this.t = 0; this.end = LAND + LONG; this.phase = 0; } }
  stop() { this.end = Math.min(this.end, this.t); }
  get busy() { return this.t < this.end + OFF; }
  step(dt) {
    this.t += dt; const { t, end } = this; if (!this.busy) { this.on = this.sway = this.press = 0; this.mesh.visible = false; return; }
    this.come = smooth(0, LAND, t) * (1 - smooth(end, end + OFF, t)); this.on = smooth(LAND * .55, LAND + .55, t) * (1 - smooth(end - .35, end + .25, t)); this.phase += dt / BEAT * this.on; const a = this.phase * TAU;
    this.x = Math.sin(a) * this.on; this.sway = Math.sin(a - .55) * this.on; this.press = this.on * (.75 + .25 * Math.cos(2 * a - .4)) + .35 * Math.exp(-(((t - LAND) / .13) ** 2)); this.turn = Math.cos(a) * this.on;
  }
  // Her head and body under it.
  apply(c) { if (!this.busy) return; const s = this.sway, p = this.press; c.head.roll += -s * .085; c.head.yaw += s * .050; c.head.pitch += p * .045; c.side += s * .022; c.hipX += s * .004; c.hipY -= p * .006; c.L.shrug += p * .10; c.R.shrug += p * .10; }
  // world(p): from her resting head into the room
  draw(world, her) {
    if (!this.busy) { her.press(0, 0); return; } const { rig, arm } = this, x = MID + .012 + this.x * .062, r = (x - MID) / .27, top = CROWN - .13 * r * r - .012 * this.press, away = 1 - this.come, at = world([x, top, .035]); her.press(x, .012 * this.press * this.come, .13);
    const lean = -r * .55 - this.turn * .06, a = unit([-Math.cos(lean), -Math.sin(lean) + .02 - .10 * away, -.20]), down = [-.10 * a[1], -1, .10], k = down[0] * a[0] + down[1] * a[1] + down[2] * a[2], palm = unit(down.map((v, i) => v - a[i] * k)), F = (u, v) => { const w = cross(u, v); return new THREE.Matrix4().makeBasis(new THREE.Vector3(...u), new THREE.Vector3(...v), new THREE.Vector3(...w)); }, u0 = unit(arm.along), k0 = arm.palm[0] * u0[0] + arm.palm[1] * u0[1] + arm.palm[2] * u0[2], v0 = unit(arm.palm.map((v, i) => v - u0[i] * k0));
    const G = new THREE.Quaternion().setFromRotationMatrix(F(a, palm).multiply(F(u0, v0).transpose())), Q = [G.x, G.y, G.z, G.w], soft = .20 + .05 * this.turn + .06 * away;
    rig.turns = rig.names.map(q.id); const S = (n, t) => rig.set(n + '.R', t); for (let f = 1; f < 5; f++) { const c = soft + .02 * f; S(`finger${f + 1}-1`, q.mul(q.axis(arm.palm, -1.6 * [0, 1, .15, -.55, -1.2][f] * .22), rig.curl(arm, f, 0, c * 1.5))); S(`finger${f + 1}-2`, rig.curl(arm, f, 1, c * 1.5)); S(`finger${f + 1}-3`, rig.curl(arm, f, 2, c)); } S('finger1-1', q.axis(arm.tip, .10)); S('finger1-2', q.axis(arm.tip, .14)); S('lowerarm02', q.id()); S('wrist', q.axis(arm.across, -.10 + .30 * away)); rig.shift = [0, 0, 0]; rig.solve();
    // the middle of the palm's skin lies on the spot; it comes and goes in a soft curve from above
    const w = rig.i['wrist.R'], mid = rig.at[rig.i['finger3-1.R']], hold = arm.wr.map((v, i) => v + (mid[i] - v) * .80 + arm.palm[i] * .030), p = q.turn(rig.Q[w], hold).map((v, i) => v + rig.T[w][i]), back = q.inv(rig.Q[w]), R = q.mul(Q, back), s = q.turn(R, p), to = [at[0] - s[0] + away * .16, at[1] - s[1] + away * away * .24 + away * .05, at[2] - s[2] + away * .05], d = this.bones.image.data, B = rig.names.length;
    for (let i = 0; i < B; i++) { d.set(q.mul(R, rig.Q[i]), i * 4); const t = q.turn(R, rig.T[i]); d[(B + i) * 4] = t[0] + to[0]; d[(B + i) * 4 + 1] = t[1] + to[1]; d[(B + i) * 4 + 2] = t[2] + to[2]; } this.bones.needsUpdate = true; this.show.value = smooth(.05, .75, this.come); this.mesh.visible = this.show.value > .004;
  }
}
