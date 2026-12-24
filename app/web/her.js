// Loads her model and moves it: eyes, eyelids, head, neck, hanging hair. All bending happens on the graphics card.
import { STUDIO, lamps } from './studio.js';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const ORDER = ['photo-torso', 'photo-curtain', 'photo-backhair', 'photo-loose', 'eyeR', 'eyeL', 'skin', 'photo-braid', 'photo-fronthair'];
const HANGS = /fronthair|lock|braid|tie/, STILL = /torso|^body|neck|choker/;
const EYES = { eyeR: [-.0625, .1085, .1535], eyeL: [.0900, .1095, .1535] };

const BRAID = /braid|tie/, HAIR = /hair|lock|braid|gathers|^cap|curtain|loose|wisps/;

// Light that moves with her. The picture already holds the light of her resting pose, so only the difference is added: at rest she looks exactly like the picture.
const SHINE = `
varying vec3 vNow, vRest, vSee; uniform float uShine, uDrift, uGlow;
vec3 lamp(float sway) { return normalize(vec3(-.19 + sway, .36, .91)); }
float gloss(vec3 n, float sharp, float sway) { return pow(max(dot(normalize(n), lamp(sway)), 0.), sharp); }
float sheen(vec3 n, float shift, float sway) {          // hair shines in a band across its strands
  n = normalize(n); vec3 t = normalize(vec3(0., -1., 0.) - n * dot(n, vec3(0., -1., 0.)) + vec3(1e-4)); t = normalize(t + n * shift); float c = dot(t, lamp(sway));
  return pow(max(1. - c * c, 0.), 26.) * pow(max(dot(n, lamp(sway)), 0.), 2.);
}
float halo(vec3 n, float shift, float sway) {           // the resting shine: a narrow band high on her hair, where a lamp above her would sit
  n = normalize(n); vec3 a = normalize(vec3(-.16 + sway, .66, .73)), t = normalize(vec3(0., -1., 0.) - n * dot(n, vec3(0., -1., 0.)) + vec3(1e-4)); t = normalize(t + n * shift); float c = dot(t, a);
  return pow(max(1. - c * c, 0.), 44.) * smoothstep(.35, .95, dot(n, a));
}
// Studio light that is there at rest too (strength uGlow): a lamp behind her on each side draws a bright edge, strongest where she faces up.
float edge(float sharp) { return pow(1. - min(abs(dot(normalize(vRest), normalize(vSee))), 1.), sharp) * smoothstep(-.35, .55, normalize(vNow).y) * (normalize(vNow).x > 0. ? 1. : .8); }
`;

const WHAT = name => HAIR.test(name) ? '.85, .85, .035, 14.' : name === 'skin' ? '.55, .5, .03, 20.' : /ear|neck|body/.test(name) ? '.7, .5, .035, 16.' : /choker/.test(name) ? '.5, .4, .04, 30.' : '.3, 0., 0., 10.';      // how each part takes the studio light: shading, edge light, gloss, sharpness

const LIDS = `
// The two lid lines of each eye, measured on her skin (13 points from one corner to the other): lower lid, upper lid.
const float LOW[26] = float[26](.1005, .0968, .0947, .0934, .0929, .0923, .0925, .0927, .0930, .0935, .0940, .0945, .0949,  .0969, .0962, .0956, .0953, .0949, .0945, .0944, .0949, .0952, .0959, .0972, .0988, .1033);
const float TOP[26] = float[26](.1044, .1083, .1108, .1126, .1131, .1134, .1133, .1126, .1115, .1088, .1054, .1014, .0975,  .0998, .1052, .1101, .1129, .1147, .1153, .1158, .1157, .1150, .1143, .1127, .1110, .1071);
`;
// Positions are handled in "face space": x to the viewer's right, y up, z towards the viewer.
const COMMON = LIDS + `
varying vec2 vEye, vOpen, vShut; varying float vOpenZ;
uniform vec4 uHead; uniform float uLag, uTime, uBreath, uBlink, uSmile, uMouth, uRound, uLower, uPuff; uniform vec2 uGaze;
varying float vStretch, vFront, vAway, vDeep, vCut, vRim; varying vec3 vSee, vNow, vRest; varying vec2 vAt, vHem; uniform float uBrow, uFrown; uniform vec3 uTug, uTugAt, uPress; uniform vec2 uFall; varying float vLock;
mat3 turn(vec3 a) { vec3 c = cos(a), s = sin(a);
  return mat3(c.y, 0., -s.y, 0., 1., 0., s.y, 0., c.y) * mat3(1., 0., 0., 0., c.x, s.x, 0., -s.x, c.x) * mat3(c.z, s.z, 0., -s.z, c.z, 0., 0., 0., 1.); }
const vec3 NECK = vec3(.0138, -.10, -.030);
void lid(inout vec3 p, vec3 eye, int first, float x0, float x1, float blink) {
  float s = (p.x - x0) / (x1 - x0), out_ = max(0., abs(s - .5) - .5); if (out_ > .30) return;
  float at = clamp(s, 0., 1.) * 12.; int i = min(int(at), 11); float f = at - float(i);
  float base = mix(LOW[first + i], LOW[first + i + 1], f) - .0012, open = mix(TOP[first + i], TOP[first + i + 1], f) + .0010 - base, d = p.y - base;
  if (d <= 0. || d >= .036) return;
  blink = min(1., blink + uFrown * .20 * smoothstep(.20, 1., first == 0 ? s : 1. - s) * (1. - blink));      // a cross look: the lids slant down towards her nose
  float shut = blink * smoothstep(.14, .02, out_);
  float to = d < open ? d * (1. - shut) : mix(open * (1. - shut), .036, (d - open) / (.036 - open));
  p.y = base + to;
  vec2 q = p.xy - eye.xy; float r = .0484 * .0484 - dot(q, q);
  if (r > 0.) p.z = max(p.z, mix(p.z, eye.z + sqrt(r), shut));
}`;

// The clasp: two gold plates that meet in the middle. A small studio is reflected in them, and it shifts a little as she moves.
const CLASP = `
varying vec3 vSee; uniform vec4 uHead; uniform float uTime;
vec3 studio(vec3 d, float blur) {
  d = normalize(d + vec3(uHead.y * .55 + .035 * sin(uTime * .35), -uHead.x * .5, 0.));
  float sky = smoothstep(-.15 - blur, .75 + blur, d.y), box = smoothstep(-.80 - blur, -.62 + blur, d.x) * smoothstep(.22 + blur, .02 - blur, d.x) * smoothstep(.20 - blur, .40 + blur, d.y) * smoothstep(.98 + blur, .84 - blur, d.y);
  float strip = smoothstep(.44 - blur, .56 + blur, d.x) * smoothstep(.86 + blur, .74 - blur, d.x) * smoothstep(-.55 - blur, -.2 + blur, d.y), dark = exp(-pow((d.y + .06) / (.13 + blur), 2.));
  return vec3(.30, .29, .31) + .55 * sky + 2.6 * box * vec3(1., .985, .97) + 1.0 * strip * vec3(.95, .97, 1.) + 2.6 * exp(-pow((d.x * .22 + d.y * .97 - .13) / .060, 2.)) + smoothstep(-.15, -.7, d.y) * vec3(.42, .33, .32) - .20 * dark;
}
// at = where on the pair of plates; everything in millimetres of one plate
vec3 clasp(vec2 at, vec3 see) {
  float side = at.x < .5 ? -1. : 1.; vec2 q = vec2((at.x - (side < 0. ? .25 : .75)) / .24 * 9.5, (at.y - .5) / .49 * 20.9), box = vec2(9.5, 20.9) - 1.5, c = abs(q) - box;
  float inn = 1.5 - (length(max(c, 0.)) + min(max(c.x, c.y), 0.)); vec2 away = max(c.x, c.y) > 0. && min(c.x, c.y) > 0. ? normalize(c) * sign(q) : (c.x > c.y ? vec2(sign(q.x), 0.) : vec2(0., sign(q.y)));
  float bevel = 1.1 * smoothstep(1.9, .2, inn), groove = exp(-pow((inn - 2.9) / .22, 2.));                                                  // polished edge, one fine line inside it
  vec2 pin = q - vec2(0., 6.2); float slot = length(vec2(max(abs(pin.x) - 1.9, 0.), pin.y)) - .75, lip = exp(-pow((slot - .25) / .30, 2.));             // a small slot in each plate
  vec2 round_ = vec2(max(abs(pin.x) - 1.9, 0.) * sign(pin.x), pin.y); round_ /= max(length(round_), .05);
  vec3 n = normalize(vec3(away * bevel + vec2(q.x * .012 + side * .05, q.y * .010) + round_ * lip * .8, 1.)); float line = sin(q.y * 23. + sin(q.x * .7) * .6) * .5 + sin(q.y * 61.) * .5;
  n = normalize(n + vec3(0., line * .012, 0.)); vec3 light = studio(reflect(-see, n), .09); float face = max(dot(n, see), 0.);
  light = mix(vec3(dot(light, vec3(.33))), light, .3) * (1. + .55 * exp(-pow((q.y - 9. + q.x * .5) / 5.5, 2.)));                // a broad soft light across the upper half
  vec3 gold = mix(vec3(1.00, .56, .15), vec3(1., .80, .46), clamp(pow(1. - face, 3.) + .42 * smoothstep(.9, 2.6, light.x), 0., 1.)), col = 1. - exp(-1.75 * light * gold);
  col *= 1. - .38 * groove; col = mix(vec3(.10, .055, .02), col, smoothstep(-.15, .15, slot)); return col * mix(.40, 1., smoothstep(.0, .55, inn));
}
`;

function bend(material, name, uniforms) {
  const eye = EYES[name], kind = STILL.test(name) ? 2 : HANGS.test(name) ? 1 : 0;
  material.onBeforeCompile = s => {
    Object.assign(s.uniforms, uniforms);
    s.vertexShader = s.vertexShader.replace('void main() {', COMMON + '\nvoid main() {').replace('#include <begin_vertex>', `
      vec3 p = vec3(-position.x, position.y, -position.z), n0 = vec3(-normal.x, normal.y, -normal.z);
      ${eye ? `vec3 e = vec3(${eye.map(v => v.toFixed(4))}); p = turn(vec3(-uGaze.y * .13, uGaze.x * .36, 0.)) * (p - e) + e; vEye = p.xy; p.z -= .007 * smoothstep(.45, .95, uBlink);   // makes room for the lids` : ''}
      ${name === 'skin' ? `
        vAt = p.xy; vec3 shut = p; vOpen = p.xy / (2.8356 - p.z); vOpenZ = smoothstep(-.035, -.012, p.z) * smoothstep(.0, .30, dot(n0, normalize(vec3(0., 0., 2.8356) - p)));                        // where this spot is in the picture, and where it is with her eyes shut
        { p.y += .0020 * max(uSmile, 0.) * exp(-pow((abs(p.x - .0138) - .036) / .026, 2.)) * smoothstep(.126, .148, p.y) * smoothstep(.205, .165, p.y) * step(.02, p.z);      // a glad face has open brows
          float mid = p.x - .0138, u = abs(mid), low = mix(.100, .1165, smoothstep(.034, .062, u)), high = smoothstep(low, .147, p.y) * smoothstep(.215, .165, p.y) * step(.02, p.z);       // brows: up when surprised; cross, they turn into a V: inner ends down and together, the arch up
          float tilt = mix(-.0105, -.0190, smoothstep(.0, .030, u)) + .0265 * smoothstep(.030, .105, u) - .0060 * smoothstep(.108, .140, u);
          p.y += high * (uBrow * .0060 * smoothstep(.115, .07, u) + uFrown * tilt * smoothstep(.175, .140, u)); p.x -= high * uFrown * .0046 * exp(-pow((u - .032) / .024, 2.)) * sign(mid); }
        lid(shut, vec3(${EYES.eyeR}), 0, -.0943, -.0288, 1.); lid(shut, vec3(${EYES.eyeL}), 13, .0579, .1227, 1.); vShut = shut.xy / (2.8356 - shut.z);
        lid(p, vec3(${EYES.eyeR}), 0, -.0943, -.0288, uBlink);
        lid(p, vec3(${EYES.eyeL}), 13, .0579, .1227, uBlink);
        { vec3 r = vec3(vAt, position.z * -1.); float front = smoothstep(.05, .12, r.z), glad = max(uSmile, 0.);      // a smile: the corners go out and up, the cheeks follow, round and full, and push the lower lids up
          for (int i = 0; i < 2; i++) { float o = i == 0 ? -1. : 1.; vec2 a = (r.xy - vec2(.0193 + o * .066, -.004)) / vec2(.036, .030);
            float apple = exp(-dot(a, a)) * front * glad; p.y += .0050 * apple; p.x += o * .0012 * apple; p.z += .0056 * apple;
            float x0 = i == 0 ? -.0943 : .0579, x1 = i == 0 ? -.0288 : .1227, s = (r.x - x0) / (x1 - x0), at = clamp(s, 0., 1.) * 12.; int n = min(int(at), 11), f = i * 13; float low = mix(LOW[f + n], LOW[f + n + 1], at - float(n)), d = r.y - low;
            float up = uLower * (1. - uBlink) * smoothstep(-.10, .30, s) * smoothstep(1.10, .70, s) * (d > 0. ? smoothstep(.0075, .0015, d) : exp(d / .016)) * front; p.y += .0072 * up; vec3 e = i == 0 ? vec3(${EYES.eyeR}) : vec3(${EYES.eyeL}); vec2 w = p.xy - e.xy; float b = .0484 * .0484 - dot(w, w); if (up > .01 && b > 0.) p.z = max(p.z, mix(p.z, e.z + sqrt(b), min(1., up * 3.))); }
          { float m = (r.x - .0193) / .0405, h = r.y + .0405, far = max(abs(m) - .75, 0.) / .72, arc = m * m * exp(-far * far * 1.25), side = m * exp(-pow(max(abs(m) - .85, 0.) / .60, 2.));      // one soft arc from corner to corner
            float tall = exp(-pow(h / (h > 0. ? .034 : .030), 2.)) * front; p.y += (uSmile > 0. ? .0178 : .0105) * uSmile * arc * tall; p.x += .0088 * glad * side * tall; p.z -= .0045 * glad * arc * tall; p.y -= .20 * h * glad * exp(-m * m * .8) * tall; }      // the lips get thinner as they stretch
          if (uPuff > .001) { float side = sign(r.x - .0193), x = abs(r.x - .0193), h = r.y + .0405; vec2 b = vec2(x - .069, r.y + .012) / vec2(.037, r.y > -.012 ? .030 : .036); float ball = exp(-dot(b, b)) * smoothstep(.0, .10, r.z) * uPuff;      // round cheeks, and a small mouth between them with its corners tucked up
            p.x += side * .0050 * ball; p.z += .0125 * ball; p.y += .0026 * ball;
            float m = x / .0405, tall = exp(-pow(h / .030, 2.)) * front * uPuff, near = exp(-pow(max(m - .9, 0.) / .55, 2.)); p.x -= side * x * (.20 + .11 * uFrown) * near * tall; float tick = exp(-pow((m - .98) / .30, 2.)); p.y += .0050 * tick * tall; p.y -= .10 * h * exp(-m * m) * tall; p.z += .0022 * exp(-m * m) * tall; }
          if (abs(uRound) > .001) { float x = r.x - .0193, m = abs(x) / .0405, h = r.y + .0405, tall = exp(-pow(h / .032, 2.)) * front, near = exp(-pow(max(m - .9, 0.) / .55, 2.)), o = max(uRound, 0.), w = max(-uRound, 0.); p.x += x * (.07 * w - .30 * o) * near * tall; p.z += .0065 * o * exp(-m * m) * tall; }      // talking: lips pushed out to a small round o, or drawn wide
          float jaw = smoothstep(-.040, -.085, r.y) * smoothstep(.0, .16, r.z); p.y -= uMouth * .0075 * jaw; p.z -= uMouth * .0030 * jaw; }` : ''}
      ${/^(neck|body|bodyneck)$/.test(name) ? 'float high = smoothstep(-.200, -.165, p.y); vOpen = p.xy / (2.8356 - p.z); vOpenZ = smoothstep(-.100, -.030, p.z) * smoothstep(mix(.12, .10, high), mix(.42, .62, high), dot(n0, normalize(vec3(0., 0., 2.8356) - p)))' + (name === 'neck' ? ' * mix(smoothstep(.0, .25, uv.y) * smoothstep(.100, .055, abs(p.x - .0138)), 1., smoothstep(.22, .42, uv.y));' : ';') : ''}
      ${name === 'neck' ? 'vCut = p.y + .194 - (.078 - p.z) * .1667;' : ''}
      ${name === 'cap' ? 'vec3 cam_ = vec3(0., 0., 2.8356); vec2 loose = p.xz; if (loose.y < -.04) { float low = clamp((.17 - p.y) / .30, 0., 1.); loose.y = -.04 + (loose.y + .04) / mix(sqrt(1. - .75 * low * low), 1. - .5 * low * low * (3. - 2. * low), .45); } vAt = vec2(p.y, length(loose - vec2(.0138, -.045))); vHem = loose - vec2(.0138, -.045); vRim = smoothstep(.50, .84, 1. - max(dot(n0, normalize(cam_ - p)), 0.)) * smoothstep(.16, .04, p.y) * smoothstep(-.06, -.12, p.x);      // as it was before it was tucked in at the nape (tuck in tools/strands.py)' : ''}
      ${BRAID.test(name) ? 'float hold = 1. - smoothstep(.0, .30, (p.y + .09) * -.64 + (p.z + .12) * .77);       // 1 at the knot behind her head, 0 where the braid rests on her shoulder' : ''}
      ${/^braidgathers/.test(name) ? 'if (uv.y < .4375) hold = 1.;       // SEAM in tools/strands.py: the first part of these locks lies on her head' : ''}
      ${/^(lock|sidewisps)/.test(name) ? `{ vec2 a = p.xy - uTugAt.xy; float up = max(a.y, 0.) / .17; p += uTug * exp(-a.x * a.x / .0081 - up * up) * smoothstep(.10, -.10, p.y); }      // somebody pulls this lock (tug.js): only what hangs loose gives, never her head
` : ''}
      ${/^(braidgathers|napehairs)/.test(name) ? '{ float low = -.105 - p.y; if (low > 0.) p.y += low * .97 * smoothstep(.1, 1.2, max(uFall.x, uFall.y)); }      // upside down the braid has swung away from here: the ends that ran into it draw back under it' : ''}
      ${name === 'photo-fronthair' ? 'vLock = smoothstep(.02, .45, p.x > .0138 ? uFall.y : uFall.x) * smoothstep(.075, .100, abs(p.x - .0138)) * smoothstep(.10, .06, p.y);      // the flat picture of the two locks goes while the real strands fall' : ''}
      ${/^(lock|sidewisps)/.test(name) ? `{      // upside down (hang.js) the two locks fall the other way: they bend round over her temple and hang past her forehead
        float side = p.x > .0138 ? 1. : -1., A = side > 0. ? uFall.y : uFall.x, dx = p.x - .0138 - side * .150, Y = .040 + min(26. * dx * dx, .06) + .010 * sin(dx * 210.), s = Y - p.y; if (s > 0. && A > .001) { const float L = .20; float R = L / A, a = min(s / L, 1.) * A, rest = max(s - L, 0.), ca = cos(a), sa = sin(a); vec2 to = normalize(vec2(side * .55, .84)), mid = vec2(.0138 + side * .150, .10); float o = clamp(dot(p.xz - mid, to), -.06, .045);
          p.xz += to * (R * (1. - ca) + sa * rest + o * ca - o); p.y = Y - (R * sa + ca * rest - o * sa); } }` : ''}
      ${eye || name === 'skin' || STILL.test(name) ? '' : 'p.y -= uPress.y * exp(-pow((p.x - uPress.x) / uPress.z, 2.)) * smoothstep(.20, .42, p.y);'}
      float w = ${name === 'neck' ? 'mix(1., smoothstep(-.285, -.03, p.y) * .92, smoothstep(.0, .3, uv.y))      /* her jaw and the back of her skull run into her neck here: the turn dies away along it */' : kind === 2 ? 'smoothstep(-.285, -.03, p.y) * .92' : BRAID.test(name) ? 'mix(.12, 1., hold)' : kind === 1 ? 'mix(.42, 1., smoothstep(-.46, -.02, p.y))' : '1.'};
      vec3 angle = uHead.xyz * w; 
      ${/^photo|^braidedge|^ear/.test(name) ? 'vec3 cam = (inverse(modelViewMatrix) * vec4(0., 0., 0., 1.)).xyz; cam.xz *= -1.;' : 'vec3 cam = vec3(0., 0., 2.8356);'}
      vec3 view = cam * turn(angle);                       // how much more this spot faces the viewer than it faced the picture's camera
      vSee = normalize(view - p); vFront = normalize(view).z; vStretch = max(dot(n0, normalize(view - p)), 0.) / max(dot(n0, normalize(vec3(0., 0., 2.8356) - p)), .03);
      ${/^braid(gathers|hairs|$)/.test(name) ? 'vec3 eyeAt = (inverse(modelViewMatrix) * vec4(0., 0., 0., 1.)).xyz; vDeep = smoothstep(.45, .85, -normalize(eyeAt).z) * smoothstep(-.185, -.125, p.y) * smoothstep(-.02, -.07, p.y) * smoothstep(-.160, -.115, p.x);' : ''}
      ${name === 'photo-curtain' ? 'vAt = p.xy;' : ''}
      ${/^ear[RL]/.test(name) ? `vAt = p.xy; vAway = -normalize(view).x * ${name.startsWith('earR') ? '-1.' : '1.'};` : ''}
      ${/^ear[RL]/.test(name) ? `{                       // both ears lie back against her head as she turns, always around the line where they are attached: the near one would show its whole inside, the far one would peep out between lock and cheek
        float side = ${name.startsWith('earR') ? '-1.' : '1.'}, root = ${name.startsWith('earR') ? '.134' : '.154'}, out_ = p.x * side - root, behind = .084 - p.z;
        float fold = ${name.startsWith('earR') ? '.44' : '.35'} * smoothstep(.03, .30, normalize(view).x * side) * smoothstep(.72, .42, normalize(view).x * side) * smoothstep(-.004, .022, behind)
          + .75 * smoothstep(.0, .16, -normalize(view).x * side) * smoothstep(-.004, .022, behind), cf = cos(fold), sf = sin(fold);
        p.x = side * (root + out_ * cf - behind * sf); p.z = .084 - behind * cf - out_ * sf; }` : ''}
      ${kind === 1 ? `
        // Hanging hair is carried by the point where it leaves the head; it swings, but never twists around the neck.
        vec3 hang = vec3(p.x, max(p.y, -.02), p.z), late = vec3(uHead.x, mix(uLag, uHead.y, w), uHead.z);
        vec3 moved = turn(late) * (hang - NECK) + NECK - hang;
        if (p.y < -.02) { moved *= w; moved.z = mix(moved.z, max(moved.z, -.006), smoothstep(-.02, -.17, p.y)); moved.x += sin(uTime * .9 + p.y * 4.) * .0016 * (1. - w); }
        ${BRAID.test(name) ? 'vec3 whole = turn(vec3(uHead.x, uHead.y + clamp(uLag - uHead.y, -.14, .14) * (1. - smoothstep(.10, 1., hold)), uHead.z)) * (p - NECK) + NECK; p = mix(p + moved, whole, hold);      // the knot turns with her hair as one piece; the swing starts further down' : 'p += moved;'}` : 'p = turn(angle) * (p - NECK) + NECK;'}
      ${HAIR.test(name) ? 'vRest = normalize(vec3(p.x - .0138, (p.y - .02) * .8, p.z + .045));' : 'vRest = n0;'} vNow = turn(angle) * vRest;                   // which way this spot looks at rest and now: the shine glides between the two
      p.y += uBreath * ${kind === 2 ? '.0022 * smoothstep(-.20, -.32, p.y)' : '.0010'};
      vec3 transformed = vec3(-p.x, p.y, -p.z);`);
    if (name === 'photo-backhair') s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n{ vec4 near_ = projectionMatrix * (mvPosition + vec4(0., 0., .018, 0.)); gl_Position.z = near_.z / near_.w * gl_Position.w; }      // the picture of her side hair lies on the solid hair; it must not dip into it along the outline');
    if (eye) {                                              // the lids and lashes shade her eyes; the shadow stays with the lid when she looks around
      const [first, x0, x1] = name === 'eyeR' ? [0, '-.0943', '-.0288'] : [13, '.0579', '.1227'];
      s.fragmentShader = s.fragmentShader.replace('void main() {', LIDS + `uniform float uBlink, uLower; uniform vec2 uTurn; varying vec2 vEye;\nvoid main() {`).replace('#include <opaque_fragment>', `
        float low_ = 0.; float at = clamp((vEye.x - ${x0}) / (${x1} - ${x0}), 0., 1.), k = at * 12.; int i = min(int(k), 11);
        float low = mix(LOW[${first} + i], LOW[${first} + i + 1], k - float(i)), top = mix(TOP[${first} + i], TOP[${first} + i + 1], k - float(i)); top = mix(top, low, clamp(uBlink, 0., 1.)); low += .0072 * uLower * (1. - uBlink) * smoothstep(0., .3, at) * smoothstep(1., .7, at); low_ = low;
        float lash = exp(-max(top - vEye.y, 0.) / .0050), rim = exp(-max(vEye.y - low, 0.) / .0012), corner = smoothstep(.16, 0., min(at, 1. - at));
        outgoingLight *= mix(vec3(1.), vec3(.50, .36, .36), .92 * lash) * mix(vec3(1.), vec3(.86, .70, .70), .7 * rim) * mix(vec3(1.), vec3(.80, .62, .63), .8 * corner);
        outgoingLight = mix(outgoingLight, vec3(.030, .008, .012), smoothstep(.62, .88, uBlink));      // no light gets in as the lids meet
        #include <opaque_fragment>`);
    }
    if (name === 'skin') s.fragmentShader = s.fragmentShader.replace('void main() {', LIDS + `varying vec2 vAt, vOpen, vShut; varying float vOpenZ;
      float opening(int o, float x0, float x1) { float s = (vAt.x - x0) / (x1 - x0); if (s < 0. || s > 1.) return 0.; float at = s * 12.; int i = min(int(at), 11); return smoothstep(.0007, .0018, min(vAt.y - mix(LOW[o + i], LOW[o + i + 1], at - float(i)), mix(TOP[o + i], TOP[o + i + 1], at - float(i)) - vAt.y)); } uniform float uBlink; uniform sampler2D uLids, uSkin; uniform float uSkinOn, uBlush, uMouth, uRound, uSmile, uPuff, uFrown;
      // Her lips part along the line between them (measured on her picture, 13 points). Everything in the picture's own pixels, y down.
      const float LINE[13] = float[13](67.4, 66.6, 63.0, 59.6, 57.6, 58.0, 58.2, 58.0, 57.5, 58.6, 61.9, 64.4, 64.6);
      vec4 lipsPart(inout vec2 at) {
        float s = (at.x + 34.) / 128., half_ = mix(.40, .485, clamp(uSmile + .2, 0., 1.)) * (1. - .16 * max(uRound, 0.)), u = (s - .5) / half_, h = 30. * uMouth * pow(max(1. - u * u, 0.), .62), k = clamp(s, 0., 1.) * 12.; int i = min(int(k), 11);
        float line = mix(LINE[i], LINE[i + 1], k - float(i)), up = h * .30, down = h * .70, top = line - up, low = line + down, aa = max(fwidth(at.y), .7), y = at.y;
        float in_ = smoothstep(-aa, aa, y - top) * smoothstep(-aa, aa, low - y) * smoothstep(.6, 2.4, h);
        if (y < line - up * .5) at.y += up * exp(-pow((top - y) / 34., 2.)); else at.y -= down * exp(-pow(max(y - low, 0.) / 52., 2.));
        if (y > top && y < low) at.y = y < mix(top, low, .3) ? line - .6 : line + .6;
        float d = y - mix(top, 57.6 - up + 9. * pow(abs(u), 3.), .75), m = abs(at.x - 29.5), long_ = min(13.5 - 2.6 * smoothstep(8., 46., m) + 1.0 * smoothstep(17., 24., m) * smoothstep(38., 30., m) * -1., 40.) * (1. - .65 * max(uRound, 0.));      // upper teeth, a little shorter to the sides
        float cut = min(abs(m), min(abs(m - 15.5), min(abs(m - 27.5), abs(m - 39.5)))), teeth = smoothstep(long_ + 1., long_ - 1., d) * smoothstep(54., 44., m);
        vec3 inside = mix(vec3(.050, .007, .010), vec3(.30, .060, .066), smoothstep(.55, 1., d / max(h, 1.)) * .8), white = vec3(.74, .655, .625) * mix(.80, 1., smoothstep(.0, 1.5, cut)) * mix(1., .52, smoothstep(12., 50., m));
        inside = mix(inside, white, teeth) * mix(.42, 1., smoothstep(0., 6., d)) * mix(.5, 1., smoothstep(1., .72, abs(u)));      // the lip's shadow lies on them
        return vec4(inside, in_);
      }
      vec4 painted(vec2 p) { vec2 at = (vec2(p.x, -p.y) * 4057.8 - vec2(-200., -252.)) / vec2(448., 160.); vec4 c = texture2D(uLids, vec2(at.x, 1. - at.y)); return at.x < 0. || at.x > 1. || at.y < 0. || at.y > 1. || vAt.x > 9. ? vec4(0.) : c; }
      void main() {`).replace('#include <alphatest_fragment>', `
      vec4 lids = painted(vShut); lids.a *= smoothstep(.60, .93, uBlink);
      diffuseColor.a *= 1. - max(opening(0, -.0943, -.0288), opening(13, .0579, .1227));                       // her eyes are eyeballs right into the corners, nothing of the picture's stays
      diffuseColor.a = max(diffuseColor.a, smoothstep(0., .35, lids.a));      // shut lids leave no slit
      #include <alphatest_fragment>`).replace('#include <opaque_fragment>', `
      vec2 lip = vec2(vOpen.x, -vOpen.y) * 4057.8; vec4 gap = lipsPart(lip); vec2 on = (lip - vec2(-232., -264.)) / vec2(468., 472.);      // painted by tools/skin.py: her face as one clean piece of skin; then tools/lids.py: her shut lids and lashes
      if (on.x > 0. && on.x < 1. && on.y > 0. && on.y < 1.) { vec4 c = texture2D(uSkin, vec2(on.x, 1. - on.y)); outgoingLight = mix(outgoingLight, c.rgb, c.a * vOpenZ * uSkinOn); }
      outgoingLight = mix(outgoingLight, gap.rgb, gap.a * vOpenZ);
      { float glad = max(uSmile, 0.); vec2 q = vec2(abs(lip.x - 29.5), lip.y); float x = 40. + (q.y - 22.) * .72, fold = exp(-pow((q.x - x) / 7., 2.)) * smoothstep(12., 34., q.y) * smoothstep(78., 54., q.y), pit = exp(-dot((q - vec2(72., 64.)) / vec2(6., 8.), (q - vec2(72., 64.)) / vec2(6., 8.))), apple = exp(-dot((q - vec2(98., 8.)) / vec2(44., 30.), (q - vec2(98., 8.)) / vec2(44., 30.)));
        outgoingLight *= mix(vec3(1.), vec3(.90, .80, .79), glad * vOpenZ * (.62 * fold + .55 * pit)) * (1. + glad * vOpenZ * vec3(.055, .012, .016) * apple); }      // where the cheek folds, and the cheek's round top
      { vec2 q = vec2(abs(lip.x - 29.5), lip.y), a = (q - vec2(86., -34.)) / vec2(30., 22.), b = (q - vec2(100., 40.)) / vec2(50., 24.); outgoingLight *= 1. + uPuff * vOpenZ * (vec3(.075, .065, .062) * exp(-dot(a, a)) - vec3(.030, .058, .054) * exp(-dot(b, b))); }      // round cheeks catch light on top and shade themselves below
      if (uFrown > .001) {      // cross brows are fuller and darker, with a small crease between them. In the picture's pixels, so they move with her skin
        vec2 q = vec2(vOpen.x, -vOpen.y) * 4057.8; float o = q.x - 27., u = abs(o), e = (u - 130.) / (u < 130. ? 84. : 70.), t = clamp((u - 42.) / 158., 0., 1.), half_ = mix(9.5, 2.2, t * t) * smoothstep(-.02, .10, (u - 42.) / 158. + .02) * smoothstep(1.03, .90, (u - 42.) / 158.);
        float d = q.y - (-229. + 15. * e * e), grain = u * .55 + d * mix(1.1, .35, t), hairs = .62 + .38 * sin(grain * 2.1 + 1.7 * sin(grain * .37 + d * .2)), body = half_ > .1 ? smoothstep(half_, half_ * .25, abs(d) + (1. - hairs) * 2.) : 0.;
        outgoingLight = mix(outgoingLight, vec3(.190, .050, .056), body * mix(.62, .90, hairs) * .80 * min(uFrown * 1.15, 1.) * vOpenZ);
        float fold = exp(-pow((u - 13. - (q.y + 200.) * .10) / 3.2, 2.)) * smoothstep(-226., -206., q.y) * smoothstep(-168., -190., q.y), dent = exp(-pow((u - 40.) / 22., 2.)) * exp(-pow((q.y + 186.) / 14., 2.));
        outgoingLight *= 1. - uFrown * vOpenZ * (vec3(.05, .08, .075) * fold + vec3(.05, .08, .075) * dent); }
      outgoingLight = mix(outgoingLight, lids.rgb, lids.a);
      { vec2 q = vec2(abs(vOpen.x * 4057.8 - 27.) - 99., -vOpen.y * 4057.8 + 26.), c = q / vec2(44., 38.), w = q / vec2(74., 60.); outgoingLight *= mix(vec3(1.), vec3(1.02, .75, .77), uBlush * (.62 * exp(-dot(c, c)) + .38 * exp(-dot(w, w))) * vOpenZ); }     // blush on her cheeks
      #include <opaque_fragment>`);
    if (name === 'neck') s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vCut; uniform float uCut;\nvoid main() {').replace('#include <alphatest_fragment>', 'if (uCut > .5 && vCut < 0.) discard;\n#include <alphatest_fragment>');
    if (/^(neck|body|bodyneck)$/.test(name)) s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec2 vOpen; varying float vOpenZ; uniform sampler2D uNeck;\nvoid main() {').replace('#include <opaque_fragment>', `
      { vec2 at = (vec2(vOpen.x, -vOpen.y) * 4057.8 + vec2(599.5, 660.5) - vec2(320., 730.)) / vec2(680., 520.);                  // painted by tools/neck.py: her neck and chest as one piece of skin
        if (at.x > 0. && at.x < 1. && at.y > 0. && at.y < 1.) { vec4 c = texture2D(uNeck, vec2(at.x, 1. - at.y)); outgoingLight = mix(outgoingLight, c.rgb, c.a * smoothstep(0., 1., vOpenZ)); } }
      #include <opaque_fragment>`);
    if (name === 'cap') s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec2 vAt, vHem; varying float vRim;\nvoid main() {').replace('#include <alphatest_fragment>', `
      { float a = atan(vHem.x, vHem.y), low = mix(-.085, -.118, smoothstep(1.15, 2.6, abs(a))) - vAt.x, long_ = 0.;                      // her hair ends in single fine tips of all lengths; below them only the hair that runs into the braid is left
        if (low > 0.) { for (int k = 0; k < 3; k++) { float q = a * (k == 0 ? 95. : k == 1 ? 167. : 290.) + float(k) * 7.3 + low * (k == 1 ? -60. : 45.), c = floor(q), h = fract(sin(c * 12.9898 + float(k) * 4.1) * 43758.5453), lump = .55 + .45 * sin(a * 23. + float(k)); long_ = max(long_, (.006 + .050 * h * h * lump) * (1. - pow(abs(fract(q) - .5) * 2., 1.6))); }
          if (low > long_) discard; } }
      #include <alphatest_fragment>`);
    if (name === 'photo-fronthair') s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vLock;\nvoid main() {').replace('#include <opaque_fragment>', 'diffuseColor.a *= 1. - vLock;\n#include <opaque_fragment>');
    if (name === 'photo-curtain') s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec2 vAt;\nvoid main() {').replace('#include <alphatest_fragment>', `
      { float s = vAt.x * 900., tips = .010 * sin(s) * sin(s * .37 + 1.) + .008 * sin(s * 2.3 + 2.), l = dot(diffuseColor.rgb, vec3(.3, .59, .11));      // the deep hair behind her neck: dark, and it ends in tips above the braid instead of a see-through veil beside her choker
        diffuseColor.a = smoothstep(.35, .65, diffuseColor.a) * smoothstep(-.128, -.120, vAt.y + tips); diffuseColor.rgb = min(l, .10) * vec3(2.05, .60, .68); }
      #include <alphatest_fragment>`);
    if (/^ear[RL]/.test(name)) s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec2 vAt; varying float vFront, vAway;\nvoid main() {').replace('#include <alphatest_fragment>', `if ((vFront > .93 && abs(vAt.x) < ${name.startsWith('earR') ? '.138' : '.158'}) || abs(vAt.x) < mix(0., .235, smoothstep(.0, .075, vAway))) discard;      // the ear on the far side goes out of sight behind her lock, from the cheek outwards; where it joins her cheek it only shows from the side\n#include <alphatest_fragment>`);
    if (name === 'lining') s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight *= vec3(.84, .60, .58);      // the moist inner corners of her eyes\n#include <opaque_fragment>');
    if (/^braid(gathers|hairs|$)/.test(name)) s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vDeep;\nvoid main() {').replace('#include <opaque_fragment>', 'outgoingLight *= mix(vec3(1.), vec3(.34, .26, .28), vDeep);      // seen from the front, where the braid begins lies in the shade of her hair and neck\n#include <opaque_fragment>');
    if (name === 'braidgatherssheet') s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `{ float hair = vMapUv.x * 900., a = fract(sin(floor(hair) * 12.9898) * 43758.5453), b = fract(sin(floor(hair / 9.) * 78.233) * 24634.6345);      // it begins hair by hair, so no edge shows where it rises out of the cap
      if (vMapUv.y < .010 + .07 * a + .06 * b) discard; }\n#include <opaque_fragment>`);
    if (name === 'choker') s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'if (!gl_FrontFacing) outgoingLight *= vec3(.40, .33, .34);      // the inside of the strap lies in shade\n#include <opaque_fragment>');
    if (name === 'chokerstone') s.fragmentShader = s.fragmentShader.replace('void main() {', CLASP + 'void main() {').replace('#include <opaque_fragment>', 'outgoingLight = clasp(vec2(vMapUv.x, 1. - vMapUv.y), normalize(vSee));\n#include <opaque_fragment>');
    if (name === 'cap') s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'if (!gl_FrontFacing) outgoingLight *= .42; else outgoingLight *= 1. + vec3(2.5, 2.1, 2.0) * vRim;      // along the outline it peeps out between the hairs of the picture: as light as they are\n      // inside of the hair lies in shadow\n#include <opaque_fragment>');
    if (/fronthair|photo-braid|braidedge|backhair|loose/.test(name)) s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vStretch, vFront;\nvoid main() {')
      .replace('#include <alphatest_fragment>', 'diffuseColor.a *= 1. - smoothstep(' + (name === 'photo-backhair' ? '1.15, 1.6' : '1.7, 3.2') + ', vStretch);' + (name === 'photo-backhair' ? ' diffuseColor.a *= smoothstep(.60, .82, vFront);' : '') + (name === 'braidedge' ? ' if (vFront < .88) discard;' : /braid|loose/.test(name) ? ' diffuseColor.a *= smoothstep(.84, .93, vFront);' : '') + '\n#include <alphatest_fragment>');     // seen from the side, the solid hair underneath takes over
    // Reflections, last of all.
    const shine = code => { s.fragmentShader = s.fragmentShader.replace('void main() {', SHINE + 'void main() {').replace('#include <opaque_fragment>', code + '\n#include <opaque_fragment>'); };
    if (HAIR.test(name)) shine(`{ float l = dot(outgoingLight, vec3(.3, .59, .11)), grain = (sqrt(l) - .42) * .55;
        float d = sheen(vNow, grain, uDrift) - sheen(vRest, grain, 0.);
        outgoingLight = outgoingLight * (1. + uShine * clamp(d, -.45, .8) * .62) + uShine * vec3(.50, .33, .33) * max(d, 0.) * l * .55;
        vec3 n = normalize(vNow); float key = dot(n, normalize(vec3(-.45, .62, .64))), fine = smoothstep(.10, .34, l);      // round shape, a soft band of shine along the strands, a bright edge
        outgoingLight *= 1. + uGlow * ${BRAID.test(name) && !name.startsWith('braidgathers') ? '0.' : '(.10 * smoothstep(.45, .98, key) - .40 * smoothstep(.66, -.40, key))'};
        ${BRAID.test(name) && !name.startsWith('braidgathers') ? '' : `outgoingLight += uGlow * vec3(1., .54, .52) * halo(vNow, grain * 1.3, uDrift) * (.06 + .94 * fine) * l * 1.10;
        outgoingLight += uGlow * vec3(1., .56, .54) * edge(3.6) * (.012 + .75 * l * (.25 + .75 * fine));`} }`);
    if (/^(neck|body|bodyneck)$/.test(name)) shine(`{ float up = smoothstep(-.05, .75, normalize(vNow).y);      // light resting on her shoulders and collarbones
        outgoingLight *= 1. + uGlow * (.01 * up - .10 * smoothstep(.35, -.4, normalize(vNow).y)); outgoingLight += uGlow * vec3(1., .90, .86) * (edge(3.6) * .10 * up + gloss(vNow, 22., uDrift) * .025); }`);
    if (name === 'skin') shine(`{ float r = (outgoingLight.r - .5 * (outgoingLight.g + outgoingLight.b)) / max(outgoingLight.r, .01); vec2 at = vOpen * 4057.8;
        float lips = smoothstep(.50, .66, r) * smoothstep(.0, 9., 80. - abs(at.x - 27.)) * smoothstep(48., 60., -at.y) * smoothstep(150., 138., -at.y);
        float soft = gloss(vNow, 9., uDrift) - gloss(vRest, 9., 0.), wet = gloss(vNow, 60., uDrift * 2.) - gloss(vRest, 60., 0.);
        outgoingLight = outgoingLight * (1. + uShine * clamp(soft, -.5, .5) * .13 * (1. - lids.a)) + uShine * vec3(1., .80, .78) * (max(wet, 0.) * .20 * lips + max(gloss(vNow, 34., uDrift) - gloss(vRest, 34., 0.), 0.) * .035 * (1. - lids.a));
        float dewy = pow(clamp(dot(outgoingLight, vec3(.3, .59, .11)) * 1.18, 0., 1.), 3.);      // her own highlights (nose, cheekbones, lower lip) get a little wetter, nothing new is painted on her face
        outgoingLight += uGlow * (1. - lids.a) * (vec3(1., .93, .90) * dewy * .10 + vec3(1., .82, .80) * lips * smoothstep(.16, .42, outgoingLight.g) * .22); outgoingLight += uGlow * vec3(1., .88, .84) * edge(3.) * .06; }`);
    if (eye) shine(`{ vec2 q = vEye - vec2(${eye[0].toFixed(4)}, ${eye[1].toFixed(4)}) - vec2(-uTurn.y * .010 + uDrift * .012, uTurn.x * .010);             // the glints stay with the light while the eye moves under them
        vec2 w = abs((q - vec2(.0042, .0030)) * mat2(.985, .17, -.17, .985)) - vec2(.0008, .0011); float lit = smoothstep(.0007, -.0004, length(max(w, 0.)) + min(max(w.x, w.y), 0.) - .0011);
        float low = smoothstep(.0044, .0012, length((q - vec2(-.0056, -.0066)) * vec2(1., 1.5))), arc = smoothstep(.0135, .0150, length(q)) * smoothstep(.0172, .0156, length(q)) * smoothstep(.2, -.9, q.y / .016);
        float open = 1. - smoothstep(.35, .75, uBlink); outgoingLight = mix(outgoingLight, vec3(1., .985, .97), lit * .84 * open); outgoingLight += open * uShine * (vec3(.95, .82, .70) * low * .16 + vec3(1., .85, .6) * arc * .07);
        vec2 e = vEye - vec2(${eye[0].toFixed(4)}, ${eye[1].toFixed(4)}); float iris = smoothstep(.0182, .0164, length(e)), ball = length(e) / .046;      // depth: the iris is a bowl, dark under the lid and lit from inside at the bottom
        outgoingLight *= 1. - uGlow * open * (iris * (.34 * smoothstep(-.002, .012, e.y) + .30 * smoothstep(.0125, .0175, length(e))) + (1. - iris) * .16 * smoothstep(.4, .85, ball));
        outgoingLight += uGlow * open * iris * (1. - lit) * outgoingLight * vec3(1.5, 1.1, .5) * smoothstep(.002, -.011, e.y) * smoothstep(.0175, .010, length(e)) * .58;
        outgoingLight += open * vec3(.8, .72, .74) * .30 * smoothstep(.0016, .0004, abs(vEye.y - low_ - .0011)) * smoothstep(.05, .3, at) * smoothstep(.95, .7, at); }`);
    if (!eye && name !== 'lining') s.fragmentShader = (/varying vec3 vNow/.test(s.fragmentShader) ? s.fragmentShader : s.fragmentShader.replace('void main() {', (/varying vec3 vSee/.test(s.fragmentShader) ? 'varying vec3 vNow;\n' : 'varying vec3 vNow, vSee;\n') + 'void main() {')).replace('void main() {', STUDIO + 'void main() {').replace('#include <opaque_fragment>', `outgoingLight = studio(outgoingLight, vNow, vSee, vec4(${WHAT(name)}));\n#include <opaque_fragment>`);
  };
  material.customProgramCacheKey = () => 'her-' + name;
}

// half: her body comes from body.js, so the bust of the picture stays away and her neck ends under the choker.
export async function loadHer(url, { half = false } = {}) {
  const { scene: root } = await new GLTFLoader().loadAsync(url);
  const lids = await new THREE.TextureLoader().loadAsync(new URL('./lids.webp', import.meta.url).href); lids.colorSpace = THREE.SRGBColorSpace; lids.anisotropy = 8;
  const neck = await new THREE.TextureLoader().loadAsync(new URL('./neck.webp', import.meta.url).href); neck.colorSpace = THREE.SRGBColorSpace; neck.anisotropy = 8;
  const face = await new THREE.TextureLoader().loadAsync(new URL('./skin.webp', import.meta.url).href); face.colorSpace = THREE.SRGBColorSpace; face.anisotropy = 8;
  const u = { ...lamps, uBrow: { value: 0 }, uFrown: { value: 0 }, uTug: { value: new THREE.Vector3() }, uFall: { value: new THREE.Vector2() }, uTugAt: { value: new THREE.Vector3(0, 9, .075) }, uPress: { value: new THREE.Vector3(0, 0, .12) }, uBlush: { value: 0 }, uShine: { value: 1 }, uGlow: { value: 1 }, uDrift: { value: 0 }, uTurn: { value: new THREE.Vector2() }, uSkin: { value: face }, uSkinOn: { value: 1 }, uNeck: { value: neck }, uLids: { value: lids }, uHead: { value: new THREE.Vector4() }, uLag: { value: 0 }, uTime: { value: 0 }, uBreath: { value: 0 }, uBlink: { value: 0 }, uSmile: { value: 0 }, uMouth: { value: 0 }, uRound: { value: 0 }, uPuff: { value: 0 }, uLower: { value: 0 }, uCut: { value: half ? 1 : 0 }, uGaze: { value: new THREE.Vector2() } };
  root.traverse(o => {
    if (!o.isMesh) return;
    const { name, map, color, alphaTest } = o.material, layer = ORDER.indexOf(name), soft = name.startsWith('photo');
    if (map) { map.anisotropy = 8; map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping; }      // edges never bleed in from the other side
    if (half && /^(body|bodyneck|bodystraps|photo-torso|photo-braid|braid|braidhairs|braidedge)$/.test(name)) { o.visible = false; return; }
    if (name === 'lashes') { o.visible = false; return; }      // the shut eye's lashes are painted now
    o.frustumCulled = false;
    for (const a of [o.geometry.index, ...Object.values(o.geometry.attributes)]) a?.onUpload(function () { this.array = null; });   // the graphics card has its own copy now: free ours
    if (map) map.onUpdate = t => { t.image?.close?.(); t.onUpdate = null; };
    if (layer >= 0) {
      o.material = new THREE.MeshBasicMaterial({ name, map, transparent: true, depthWrite: name === 'skin', alphaTest: soft ? 0 : .02 });
      o.renderOrder = 1 + layer;
    } else {
      o.material = new THREE.MeshBasicMaterial({ name, map, color, alphaTest, side: THREE.DoubleSide });
      if (alphaTest) Object.assign(o.material, { alphaToCoverage: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.ZeroFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor });
    }
    bend(o.material, name, u);
  });
  root.rotation.y = Math.PI;
  let lag = 0, speed = 0;
  const limit = (v, m) => m * Math.tanh(v / m);
  return {
    root,
    tug(t) { if (t) { u.uTugAt.value.set(t.at[0], t.at[1], .11); u.uTug.value.set(...t.by); } else u.uTug.value.set(0, 0, 0); }, press(x, much) { u.uPress.value.set(x, much, .13); },
    fall(a, b) { u.uFall.value.set(a, b); },
    paint(on) { u.uSkinOn.value = on ? 1 : 0; },
    pose(p, dt, time, chest = [0, 0]) {                     // p comes from motion.js; chest: how far her chest itself is turned (right, down)
      const yaw = limit(p.headYaw, .30), pitch = limit(p.headPitch, .17);
      for (let n = Math.ceil(dt * 240), h = dt / n, k = 0; k < n; k++) { speed += ((yaw - lag) * 38 - speed * 5) * h; lag += speed * h; }        // hanging hair arrives late and settles
      u.uHead.value.set(pitch, yaw, limit(p.headRoll, .14), 0); u.uLag.value = lag; u.uTime.value = time; u.uDrift.value = .045 * Math.sin(time * .31) + .02 * Math.sin(time * .73); u.uTurn.value.set(pitch, yaw);
      u.uBrow.value = p.brow ?? 0; u.uFrown.value = p.frown ?? 0; u.uBlush.value = Math.max(0, ((p.blush ?? .4) - .4) / .6);      // the picture's own blush is .4
      u.uBreath.value = p.breath ?? 0; u.uSmile.value = p.smile ?? 0; u.uMouth.value = Math.max(0, Math.min(1.45, p.mouth ?? 0)); u.uPuff.value = Math.max(0, Math.min(1.2, p.puff ?? 0)); u.uRound.value = Math.max(-1, Math.min(1, p.round ?? 0)); u.uLower.value = Math.max(0, Math.min(1, p.lower ?? 0)); {      // left alone, her eyes stay on the spot she looks at whatever her head and chest do
        const free = Math.max(0, Math.min(1, p.free ?? 0)), x = limit(((p.aimX ?? 0) - yaw - chest[0]) / .36, 1.15), y = limit(((p.aimY ?? 0) + pitch + chest[1]) / .13, 1.5); u.uGaze.value.set(p.gazeX + (x - p.gazeX) * free, p.gazeY + (y - p.gazeY) * free); }
      const shut = Math.max(-.12, 1 - p.lids / .78); u.uBlink.value = Math.min(1, shut < .6 ? shut : .6 + (shut - .6) * 2.1);      // nearly shut looks like a slip: the lids go on and meet
    },
  };
}

export function herCamera(width, height) {                  // the reference picture's own lens, moved to fit the window
  const cam = new THREE.PerspectiveCamera(2 * Math.atan(656 / 4057.8) * 180 / Math.PI, width / height, .1, 20);
  cam.position.set(0, 0, 2.8356);
  cam.setViewOffset(width, height, 0, -height * .028, width, height);      // the cut edge of the picture stays below the window
  return cam;
}
