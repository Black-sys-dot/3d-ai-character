// Draws her face onto a canvas that is projected onto the front of the head.
// Everything is in head units, so a feature sits where the 3D model has it.
const S = 2048;
const SKIN = '#f7e4de';

export const REST = {
  open: .70,        // upper lids, 0 closed .. 1 wide
  lower: 0,         // lower lids pushed up (smiling, squinting)
  lookX: 0, lookY: 0,
  spin: 0,          // ring rotation, radians
  brow: 0,          // + raised, - lowered
  frown: 0,         // inner brow ends pulled down
  smile: .10,       // mouth corners
  mouth: .10,       // how far the lips part
  blush: .45,
};
export const EXPRESSIONS = {
  rest: {},
  smile: { smile: .85, lower: .35, open: .82, blush: .8, mouth: 0, brow: .15 },
  annoyed: { open: .52, lower: .22, frown: 1, brow: -.35, smile: -.55, mouth: 0, blush: .25, lookX: .25 },
  sleepy: { open: .22, brow: .45, smile: -.05, mouth: .55, lookY: -.4 },
  surprised: { open: 1.12, brow: .9, mouth: .75, smile: 0, blush: .5 },
};

export class Face {
  constructor() {
    this.canvas = Object.assign(document.createElement('canvas'), { width: S, height: S });
    this.g = this.canvas.getContext('2d');
    this.set({});
  }

  set(expression) {
    const e = { ...REST, ...expression }, g = this.g;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = SKIN; g.fillRect(0, 0, S, S);
    // From here on: x right, y up, origin at the centre of the face plane.
    g.setTransform(S, 0, 0, -S, S / 2, S * 3.95);
    g.lineCap = g.lineJoin = 'round';
    this.shading(e);
    for (const side of [-1, 1]) {
      g.save(); g.translate(side * .172, 3.385); g.scale(side * 1.14, 1.14);   // local +x points outward
      this.eye(e, side); this.brow(e);
      g.restore();
    }
    this.nose(); this.mouth(e);
  }

  glow(x, y, rx, ry, colour, alpha) {
    const g = this.g;
    g.save(); g.translate(x, y); g.scale(rx, ry);
    const r = g.createRadialGradient(0, 0, 0, 0, 0, 1);
    r.addColorStop(0, `rgba(${colour},${alpha})`); r.addColorStop(.5, `rgba(${colour},${alpha * .45})`); r.addColorStop(1, `rgba(${colour},0)`);
    g.fillStyle = r; g.fillRect(-1, -1, 2, 2); g.restore();
  }

  shading(e) {
    for (const s of [-1, 1]) {
      this.glow(s * .265, 3.275, .13, .075, '232,120,130', .42 * e.blush);
      this.glow(s * .075, 3.41, .05, .10, '196,120,128', .20);          // beside the bridge
      this.glow(s * .30, 3.12, .12, .16, '190,120,130', .14);           // under the cheekbone
    }
    this.glow(0, 3.36, .022, .11, '255,250,248', .55);
    this.glow(0, 3.095, .07, .022, '190,110,115', .22);                 // under the lower lip
    this.glow(0, 3.045, .06, .04, '255,248,246', .35);
  }

  eye(e, side) {
    const g = this.g;
    const inner = [-.092, -.022], outer = [.094, .010];
    const low = [[-.045, -.060 + .030 * e.lower], [.055, -.062 + .034 * e.lower]];
    const o = e.open, up = low.map(([x, y], i) => [x + (i ? .004 : -.006), y + (i ? .148 : .142) * o]);
    const upper = p => p.bezierCurveTo(...up[0], ...up[1], ...outer);
    const shape = new Path2D(); shape.moveTo(...inner); upper(shape); shape.bezierCurveTo(...low[1], ...low[0], ...inner);
    const lid = new Path2D(); lid.moveTo(...inner); upper(lid);

    // Pink shadow around the eye, strongest at the outer corner.
    this.glow(.015, .020, .145, .085, '214,104,124', .55);
    this.glow(.080, -.005, .070, .060, '196,70,98', .50);
    this.glow(.010, -.050, .100, .034, '206,96,116', .42);

    g.save(); g.clip(shape);
    g.fillStyle = '#f3ecee'; g.fillRect(-.2, -.2, .4, .4);
    const ix = side * e.lookX * .030 - .002, iy = .006 + e.lookY * .020, R = .0560;
    g.save(); g.translate(ix, iy); g.scale(.94, 1);
    const disc = (r, c) => { g.fillStyle = c; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); };
    disc(R, '#241009');
    const y = g.createRadialGradient(0, -.02, .004, 0, 0, R);
    y.addColorStop(0, '#ffe95c'); y.addColorStop(.6, '#f8c91d'); y.addColorStop(1, '#d9940b');
    disc(R * .925, y);
    g.strokeStyle = '#1f1206';
    [.76, .56, .36].forEach((k, i) => {
      g.save(); g.rotate(e.spin * (i % 2 ? -1 : 1) + i * 1.9);
      g.lineWidth = .0046 - i * .0004;
      g.beginPath(); g.ellipse(0, 0, R * k * 1.035, R * k * .965, 0, 0, 7); g.stroke(); g.restore();
    });
    disc(R * .13, '#1f1206');
    g.restore();
    // Lid shadow over the top of the eyeball, then two catchlights.
    g.save(); g.lineWidth = .034; g.strokeStyle = 'rgba(70,24,40,.30)'; g.stroke(lid); g.lineWidth = .016; g.stroke(lid); g.restore();
    g.fillStyle = 'rgba(255,255,255,.95)'; g.beginPath(); g.ellipse(ix - side * .021, iy + .021, .0085, .0105, 0, 0, 7); g.fill();
    g.fillStyle = 'rgba(255,255,255,.55)'; g.beginPath(); g.arc(ix + side * .020, iy - .024, .0050, 0, 7); g.fill();
    g.restore();

    // Tear duct, lower rim, crease.
    g.fillStyle = 'rgba(222,120,128,.9)'; g.beginPath(); g.ellipse(inner[0] + .006, inner[1] + .002, .007, .0045, 0, 0, 7); g.fill();
    g.strokeStyle = 'rgba(150,52,72,.75)'; g.lineWidth = .0036;
    g.beginPath(); g.moveTo(inner[0] + .012, inner[1] - .006); g.bezierCurveTo(...low[0], ...low[1], ...outer); g.stroke();
    g.strokeStyle = 'rgba(150,62,78,.70)'; g.lineWidth = .0042;
    g.beginPath(); g.moveTo(inner[0] + .016, .018 + .030 * o); g.bezierCurveTo(up[0][0], up[0][1] + .034, up[1][0], up[1][1] + .034, outer[0] + .006, outer[1] + .032); g.stroke();

    // Upper lash line thickening into a wing, with separate lashes.
    const at = (t, P = [inner, ...up, outer]) => { const a = 1 - t, w = [a * a * a, 3 * a * a * t, 3 * a * t * t, t * t * t];
      return [0, 1].map(k => P.reduce((s, p, i) => s + p[k] * w[i], 0)); };
    g.fillStyle = '#2b0f18'; g.beginPath(); g.moveTo(...inner);
    for (let t = 0; t <= 1.001; t += .05) { const p = at(t); g.lineTo(p[0], p[1] + .003 + .011 * t); }
    g.lineTo(outer[0] + .034, outer[1] + .024); g.lineTo(outer[0] + .002, outer[1] - .005);
    for (let t = 1; t >= -.001; t -= .05) { const p = at(t); g.lineTo(p[0], p[1] - .002 - .002 * t); }
    g.fill();
    g.strokeStyle = '#2b0f18';
    const droop = Math.min(1, o + .15) * 2 - 1;                          // lashes point down when closed
    for (let i = 0; i < 19; i++) {
      const t = .22 + i * .043, p = at(t), L = (.007 + .021 * t * t) * (i % 2 ? 1 : .72), lean = .15 + 1.0 * t;
      g.lineWidth = .0036;
      g.beginPath(); g.moveTo(p[0], p[1] + .006 * droop);
      g.quadraticCurveTo(p[0] + lean * L * .4, p[1] + L * .8 * droop, p[0] + lean * L, p[1] + L * 1.05 * droop + .004); g.stroke();
    }
    const down = [inner, ...low, outer];
    g.strokeStyle = 'rgba(70,24,38,.75)'; g.lineWidth = .0020;
    for (let i = 0; i < 8; i++) { const t = .42 + i * .07, p = at(t, down); g.beginPath(); g.moveTo(...p); g.lineTo(p[0] + .006 * t, p[1] - .010 - .004 * t); g.stroke(); }
  }

  brow(e) {
    const g = this.g, y = .128 + .030 * e.brow, d = -.034 * e.frown;
    g.fillStyle = 'rgba(150,72,74,.60)';
    g.beginPath(); g.moveTo(-.088, y - .006 + d); g.quadraticCurveTo(.015, y + .026 + d * .2, .118, y - .010);
    g.quadraticCurveTo(.015, y + .010 + d * .2, -.090, y - .022 + d); g.fill();
  }

  nose() {
    const g = this.g;
    this.glow(0, 3.268, .042, .016, '186,92,100', .55);
    g.strokeStyle = 'rgba(140,58,68,.75)'; g.lineWidth = .0056;
    for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * .010, 3.271); g.quadraticCurveTo(s * .019, 3.279, s * .027, 3.273); g.stroke(); }
    this.glow(.004, 3.315, .013, .013, '255,255,255', .75);
  }

  mouth(e) {
    const g = this.g, y = 3.172, w = .078 + .012 * Math.max(0, e.smile) - .018 * Math.max(0, e.mouth - .3);
    const c = .032 * e.smile, gap = .036 * e.mouth, top = y + gap * .35, bot = y - gap, L = [-w, y + c], R = [w, y + c];
    const lips = new Path2D();
    lips.moveTo(...L); lips.quadraticCurveTo(-w * .55, top + .023, -.015, top + .0265); lips.quadraticCurveTo(0, top + .0195, .015, top + .0265);
    lips.quadraticCurveTo(w * .55, top + .023, ...R); lips.bezierCurveTo(w * .62, bot - .036, w * .28, bot - .041, 0, bot - .041);
    lips.bezierCurveTo(-w * .28, bot - .041, -w * .62, bot - .036, ...L);
    this.glow(0, y - .005, w * 1.35, .058, '206,96,106', .30);
    const tint = g.createLinearGradient(0, top + .027, 0, bot - .041);
    tint.addColorStop(0, '#cf7a83'); tint.addColorStop(.42, '#b95767'); tint.addColorStop(.6, '#cc6f7c'); tint.addColorStop(1, '#db929a');
    g.fillStyle = tint; g.fill(lips);
    // The opening: a dark line at rest, a real gap when she talks or yawns.
    g.fillStyle = '#6b2433'; g.beginPath(); g.moveTo(...L);
    g.bezierCurveTo(-w * .5, top + .002, -.02, top + .005, 0, top - .001); g.bezierCurveTo(.02, top + .005, w * .5, top + .002, ...R);
    g.bezierCurveTo(w * .5, bot - .003, .02, bot - .003, 0, bot - .003); g.bezierCurveTo(-.02, bot - .003, -w * .5, bot - .003, ...L); g.fill();
    g.save(); g.clip(lips); this.glow(.006, bot - .020, .030, .009, '255,236,238', .75); this.glow(0, top + .018, .030, .005, '255,220,224', .40); g.restore();
  }
}
