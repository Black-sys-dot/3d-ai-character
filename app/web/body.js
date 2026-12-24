// Her body from the choker down: skin, clothes and their movement. tools/body/ builds body.bin; rig.js turns poses into bones.
import * as THREE from 'three';
import { Cloth } from './cloth.js';
import { Rig, add, q, relaxed, unit } from './rig.js';
import { Rope, ROPE } from './rope.js';
import { Touch } from './touch.js';
import { STUDIO, lamps } from './studio.js';

const MID = .0138, GRAVITY = 13;

const BEND = `
uniform highp sampler2D uBones, uCloth; uniform vec4 uHead; uniform float uBreath, uSink, uDeep; uniform vec4 uElbow[2]; uniform vec3 uElbowM[2], uElbowN[2];
in vec4 boneA, boneB, shareA, shareB; in vec3 pivot;
in float ao; out float vAo; uniform highp sampler2D uRope;
// The shade on a spot, with the braid lying there or without it: it goes along when somebody pulls the braid away.
float shaded(vec3 p) {
  float two = floor(ao * .5), with_ = ao - two * 2., bare = two / 1023.; if (bare - with_ < .015) return with_; with_ = mix(with_, bare, .30);
  float near = 9.; for (int i = 5, n = textureSize(uRope, 0).x; i < n; i++) { vec3 d = texelFetch(uRope, ivec2(i, 0), 0).xyz - p; near = min(near, dot(d, d)); } return mix(bare, with_, smoothstep(.125, .055, sqrt(near)));
}
out vec3 vAt, vN, vN0, vP;
vec3 spin(vec4 q, vec3 v) { vec3 t = 2. * cross(q.xyz, v); return v + q.w * t + cross(q.xyz, t); }
mat3 turnHead(vec3 a) { vec3 c = cos(a), s = sin(a); return mat3(c.y, 0., -s.y, 0., 1., 0., s.y, 0., c.y) * mat3(1., 0., 0., 0., c.x, s.x, 0., -s.x, c.x) * mat3(c.z, s.z, 0., -s.z, c.z, 0., 0., 0., 1.); }
const vec3 NECK = vec3(.0138, -.10, -.030);
// Each point turns by the mix of its bones' turns around its own pivot, so a bent joint keeps its volume and never folds in on itself.
void bend(inout vec3 p, inout vec3 n) {
  float w = smoothstep(-.285, -.03, p.y) * .92 * smoothstep(.26, .16, abs(p.x - .0138)); if (w > 0.) { mat3 m = turnHead(uHead.xyz * w); p = m * (p - NECK) + NECK; n = m * n; }      // the neck, exactly as her.js turns it
  p.z += uBreath * .0075 * smoothstep(-.90, -.55, p.y) * smoothstep(-.28, -.50, p.y) * smoothstep(.34, .20, abs(p.x - .0138)) * step(0., p.z); p.y += uBreath * .0022 * smoothstep(-1.0, -.45, p.y);
  for (int s = 0; s < 2; s++) {      // a bent elbow shows its bone: a point on the outside, and flat sides; without it the arm bends like a hose
    float B = uElbow[s].w; vec3 d = p - uElbow[s].xyz; if (B < .001 || dot(d, d) > .04) continue; vec3 m = uElbowM[s], h = uElbowN[s], o = cross(m, h); float a = dot(d, m), b = dot(d, h), u = dot(d, o);
    float tip = .020 * B * exp(-a * a / .0020 - b * b / .0009) * smoothstep(-.01, .05, u), flat_ = .16 * B * exp(-a * a / .0050); p += o * tip - h * b * flat_; n = normalize(n + tip * (m * a / .0010 + h * b / .00045)); }
  vec4 r = vec4(0.), first; vec3 c = vec3(0.), pv = pivot;
  for (int i = 0; i < 8; i++) { float s = i < 4 ? shareA[i] : shareB[i - 4]; if (s <= 0.) continue; int b = int(i < 4 ? boneA[i] : boneB[i - 4]);
    vec4 k = texelFetch(uBones, ivec2(b, 0), 0); vec3 t = texelFetch(uBones, ivec2(b, 1), 0).xyz; if (i == 0) first = k; r += (dot(k, first) < 0. ? -s : s) * k; c += s * (spin(k, pv) + t); }
  r = normalize(r); p = spin(r, p - pv) + c; n = spin(r, n);
}
`;
const HANG = `
in vec4 ctrlA, ctrlB, pullA, pullB; uniform float uTied, uRide, uSlack;
void hang(inout vec3 p, inout vec3 n, float slack) {                  // the live cloth: how far the controls around this point have moved, and how they have turned
  vec3 d = vec3(0.); vec4 r = vec4(0.);
  for (int i = 0; i < 8; i++) { float s = i < 4 ? pullA[i] : pullB[i - 4]; int c = int(i < 4 ? ctrlA[i] : ctrlB[i - 4]); d += s * texelFetch(uCloth, ivec2(c, 0), 0).xyz; r += s * texelFetch(uCloth, ivec2(c, 1), 0); }
  r = normalize(mix(normalize(r), vec4(0., 0., 0., 1.), slack)); if (uTied > .5) { vec3 at = vec3(0.); for (int i = 0; i < 8; i++) { float s = i < 4 ? pullA[i] : pullB[i - 4]; at += s * texelFetch(uCloth, ivec2(int(i < 4 ? ctrlA[i] : ctrlB[i - 4]), 2), 0).xyz; } p = at + spin(r, p - at); }
  p += d; n = spin(r, n);
}
void hang(inout vec3 p, inout vec3 n) { hang(p, n, 0.); }
// The drawn cloth rides on the live cloth itself: every control carries its patch of the resting cloth, turned the way it is turned now, and a point is the soft mix of the patches around it.
// (Skinning each fine point to her bones and adding the cloth's movement afterwards bent the two by different rules: under a lifted arm the layers cut through each other.)
// Close to the neckline and the cuffs it still follows her body: there it is sewn to firm bands.
void ride_(inout vec3 p, inout vec3 n, vec3 at, vec3 m) {
  at.z += uBreath * .0075 * smoothstep(-.90, -.55, at.y) * smoothstep(-.28, -.50, at.y) * smoothstep(.34, .20, abs(at.x - .0138)) * step(0., at.z);
  vec3 x = vec3(0.); vec4 r = vec4(0.), first;
  for (int i = 0; i < 8; i++) { float s = i < 4 ? pullA[i] : pullB[i - 4]; if (s <= 0.) continue; int c = int(i < 4 ? ctrlA[i] : ctrlB[i - 4]); vec4 k = texelFetch(uCloth, ivec2(c, 3), 0); if (r == vec4(0.)) first = k;
    r += (dot(k, first) < 0. ? -s : s) * k; x += s * (texelFetch(uCloth, ivec2(c, 0), 0).xyz + texelFetch(uCloth, ivec2(c, 2), 0).xyz + spin(k, at - texelFetch(uCloth, ivec2(c, 4), 0).xyz)); }
  p = mix(p, x, uRide); n = normalize(mix(n, spin(normalize(r), m), uRide));
}
`;
// Hands and forearms push the drawn cloth in front of them away, exactly where they are: the live cloth is coarser than a finger.
const HANDS = 20;      // cones: per side the forearm, four fingers with their part of the palm in two pieces, the thumb
const YIELD = `
uniform vec4 uUpperA[2], uUpperB[2]; uniform vec4 uHandA[${HANDS}], uHandB[${HANDS}], uReach[2]; in float arm;
// A sleeve lies around its own forearm, never in it. In a bent elbow its lower side slides down off the arm instead of around it.
void own_(inout vec3 p) {
  { int s = arm > .5 ? 0 : arm < -.5 ? 1 : -1; if (s >= 0) { int i = s * ${HANDS / 2}; vec3 a = uHandA[i].xyz, d = uHandB[i].xyz - a, o; float t = clamp(dot(p - a, d) / dot(d, d), 0., 1.), r = mix(uHandA[i].w, uHandB[i].w, t) + .010, l; o = p - a - d * t; l = length(o); if (l < r && l > 1e-5) p += o / l * (r - l);
    a = uUpperA[s].xyz; d = uUpperB[s].xyz - a; t = clamp(dot(p - a, d) / dot(d, d), .35, 1.); r = mix(uUpperA[s].w, uUpperB[s].w, t); o = p - a - d * t; l = length(o); if (l < r && l > 1e-5) p += o / l * (r - l) * smoothstep(.35, .55, t); } }      // and a deep fold never dips into her upper arm
}
void yield_(inout vec3 p, vec3 n) {
  for (int s = 0; s < 2; s++) {
    if (arm * (s == 0 ? 1. : -1.) > .5 || distance(p, uReach[s].xyz) > uReach[s].w) continue;      // a sleeve lies around its own arm; only the other one can press on it
    for (int i = s * ${HANDS / 2}; i < (s + 1) * ${HANDS / 2}; i++) {
      vec3 a = uHandA[i].xyz, d = uHandB[i].xyz - a; float t = clamp(dot(p - a, d) / dot(d, d), 0., 1.), r = mix(uHandA[i].w, uHandB[i].w, t); vec3 o = p - a - d * t; float l = length(o); if (l >= r || l < 1e-5) continue;
      float k = dot(o, n), into = k + sqrt(max(k * k + r * r - l * l, 0.)); p += mix(-n * into, o / l * (r - l), smoothstep(-.15, .35, k / l));      // pressed in, the way cloth gives under a hand
    }
  }
}
`;
// The drawn sleeve stays outside of her trunk with the blouse on it, point by point: the live cloth is too coarse to keep two layers of cloth from cutting through each other.
const CLEAR = `
uniform sampler2D uTrunk; uniform vec4 uTrunkQ, uTrunkY; uniform vec3 uTrunkT;
void clear_(inout vec3 p) {
  float m = smoothstep(.80, 1., abs(arm)); if (m <= 0. || uTrunkY.w < .5) return;
  vec3 o = spin(vec4(-uTrunkQ.xyz, uTrunkQ.w), p - uTrunkT); float y = (o.y - uTrunkY.x) / (uTrunkY.y - uTrunkY.x); if (y < 0. || y > 1.) return;
  vec2 c = vec2(o.x - ${MID}, o.z - uTrunkY.z), size = vec2(textureSize(uTrunk, 0)); float d = max(length(c), 1e-5), r = texture(uTrunk, vec2(atan(c.x, c.y) / 6.2831853 + .5 / size.x, (y * (size.y - 1.) + .5) / size.y)).r + .009;
  if (d < r) p += spin(uTrunkQ, vec3(c.x, 0., c.y) / d * (r - d) * m * smoothstep(0., .05, y) * smoothstep(1., .93, y));
}
`;
const LIGHT = `
precision highp float; precision highp sampler2D;
in vec3 vAt, vN, vN0, vP; out vec4 colour; uniform float uShade; uniform sampler2D uShadow; uniform mat4 uLamp;
const vec3 KEY = normalize(vec3(-.42, .62, .66)), FILL = normalize(vec3(.75, .10, .55)), REAR = normalize(vec3(.25, .55, -.80));
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
${STUDIO}
uniform sampler2D uCrease, uWeave, uSkin; in float vAo;
// Light as it falls in a bright room: a wide sky from above, a warm window in front, a little from the other side and from behind. a: how open the spot is, s: shadow of the window.
const vec3 SUN = vec3(1.03, .99, .95), SKY = vec3(.900,.918,.965), FLOOR = vec3(.66, .62, .62);
vec3 room(vec3 n, float a, float s, vec3 soft) {
  float k = dot(n, KEY); vec3 wrap = smoothstep(-soft, vec3(1.), vec3(k)); return mix(FLOOR, SKY, smoothstep(-.9, .9, n.y)) * .50 * a + SUN * .62 * wrap * mix(vec3(.30), vec3(1.), s) * mix(.72, 1., a) + SKY * (.12 * max(dot(n, FILL), 0.) + .16 * smoothstep(-.2, 1., dot(n, REAR))) * a;
}
vec3 open_(float a, vec3 c) { vec3 x = 2.04 * c - .332, y = -4.795 * c + .642, z = 2.755 * c + .690; return max(vec3(a), ((a * x + y) * a + z) * a); }      // light goes back and forth between bright walls of a fold: it takes their colour instead of going black
vec3 bump(vec3 n, vec2 at, vec2 slope) {                   // tilts n by a height map's slope (height and at in her units); works without stored directions
  vec3 a = dFdx(vP), b = dFdy(vP), r = cross(b, n), t = cross(n, a); float d = dot(a, r); vec3 g = sign(d) * (dot(slope, dFdx(at)) * r + dot(slope, dFdy(at)) * t); return normalize(max(abs(d), 1e-12) * n - g);
}
vec3 around3() { vec3 w = pow(abs(normalize(vN0)), vec3(4.)); w.y *= .3; return w / (w.x + w.y + w.z); }      // which side of her a spot looks to
vec3 creased(vec3 n, float much, float size) {             // the folds cotton gets from being worn
  vec3 w = around3(); vec2 a = vAt.xy / size, b = vAt.zy / size + .37; vec3 x = texture(uCrease, a).rgb - .5, y = texture(uCrease, b).rgb - .5; return bump(bump(n, vAt.xy, x.xy * much * (w.z + w.y)), vAt.zy, y.xy * much * w.x);
}
float deep_(float size) { vec3 w = around3(); return (texture(uCrease, vAt.xy / size).b - .5) * (w.z + w.y) + (texture(uCrease, vAt.zy / size + .37).b - .5) * w.x; }
const vec2 LONG_ = vec2(.36, 1.5);                         // folds that hang: the same creases, drawn out downwards
vec3 folds(vec3 n, float much) { vec3 w = around3(); vec3 x = texture(uCrease, vAt.xy / LONG_ + vec2(.11, .3)).rgb - .5, y = texture(uCrease, vAt.zy / LONG_ + vec2(.62, .1)).rgb - .5; return bump(bump(n, vAt.xy, x.xy * vec2(1., .24) * much * w.z), vAt.zy, y.xy * vec2(1., .24) * much * w.x); }
float fold_() { vec3 w = around3(); return (texture(uCrease, vAt.xy / LONG_ + vec2(.11, .3)).b - .5) * w.z + (texture(uCrease, vAt.zy / LONG_ + vec2(.62, .1)).b - .5) * w.x; }
vec3 threads(vec3 n, float much) { vec3 w = around3(); vec3 x = texture(uWeave, vAt.xy * 3.1).rgb - .5, y = texture(uWeave, vAt.zy * 3.1).rgb - .5; return bump(bump(n, vAt.xy, -x.xy * much * w.z), vAt.zy, -y.xy * much * w.x); }
vec3 cotton(vec3 n, vec3 see, float a, float s, vec3 c) {  // matt cloth: no gloss, only a soft fuzz of light where it turns away
  vec3 e = room(n, 1., s, vec3(.02)) * open_(a * a, c * .92) * .97; float f = pow(1. - max(dot(n, see), 0.), 3.); vec3 h = normalize(KEY + see); return c * e * (1. + .16 * f * a) + SUN * .022 * pow(max(dot(n, h), 0.), 5.) * s * a;
}
float hash(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
float lit(float bias) {                                   // soft shadow of arms, sleeves and hem on what lies behind them
  vec4 l = uLamp * vec4(vP, 1.); vec3 s = l.xyz * .5 + .5; if (s.x < 0. || s.x > 1. || s.y < 0. || s.y > 1.) return 1.; float sum = 0., a = hash(vec3(gl_FragCoord.xy, 1.)) * 6.283;
  for (int i = 0; i < 12; i++) { float r = sqrt((float(i) + .5) / 12.) * .0085, t = a + float(i) * 2.39996; float d = texture(uShadow, s.xy + r * vec2(cos(t), sin(t))).r; sum += smoothstep(bias * 2.2, bias, s.z - d); }
  return sum / 12.;
}
void done(vec3 c) {
  vec3 up = vec3(.0138, .14, .0) - vP; float d = dot(up, up); c *= 1. - uMood.w * vec3(.55, .72, .70) * clamp(.085 / d * (dot(normalize(vN), up / sqrt(d)) * .6 + .4), 0., .6);      // her head and hair keep some light off her shoulders and chest
  colour = vec4(clamp(studio(c, vN, cameraPosition - vP, WHAT), 0., 1.), 1.);
}      // sharpen.js turns it into screen colours
`;
// how each material takes the studio light: shading, edge light, gloss, sharpness of the gloss
const WHAT = { skin: [.45, .20, .010, 9], top: [.35, .10, 0, 10], ruffle: [.35, .10, 0, 10], trim: [.35, .12, 0, 20], shorts: [.40, .10, 0, 10], braidring: [.4, .4, 0, 10], tracker: [.4, .15, 0, 10] };
const paint_ = name => LIGHT.replace('WHAT', `vec4(${(WHAT[name] ?? [.7, .75, .03, 12]).map(x => x.toFixed(3)).join(', ')})`);
const SKIN = `
in vec3 vNail; in vec2 vOpen, vChart; in float vFront, vCalm; uniform sampler2D uNeck;
void main() {
  if (vAt.y > -.192 + (.078 - vAt.z) * .1667) discard;                        // under her choker the neck of her head takes over
  vec3 n0 = normalize(vN), n = n0, see = normalize(cameraPosition - vP); float shade = lit(.012), hand = step(vChart.y, .35) * smoothstep(-1.02, -1.11, vAt.y), a = mix(clamp(vAo * 1.06, 0., 1.), 1., .45 * hand), keep = (1. - vCalm) * mix(1., .50, hand), px = 1. / 2048.;
  vec3 t = mix(vec3(.49, .51, .50), texture(uSkin, vChart).rgb, keep);      // calm where the picture is cut and on her hands, whose photograph is much rougher than her arms'
  float hu = texture(uSkin, vChart + vec2(px, 0.)).b - texture(uSkin, vChart - vec2(px, 0.)).b, hv = texture(uSkin, vChart + vec2(0., px)).b - texture(uSkin, vChart - vec2(0., px)).b;
  n = bump(n, vChart, vec2(hu, hv) / (2. * px) * mix(.0040, .0009, step(.5, vChart.y)) * keep);      // knuckles, tendons and creases from the photograph
  float grain = noise(vAt * 95.) * .6 + noise(vAt * 210.) * .4 - .5, blot = noise(vAt * 13. + 3.) * .6 + noise(vAt * 31.) * .4 - .5, tone = (t.r - .5) * .5, red = (t.g - .5) * .5 + blot * .050;
  vec3 base = lin(vec3(.925, .800, .768)) * exp(tone * mix(1.15, .6, step(.5, vChart.y)) + grain * .035 + blot * .05) * exp(vec3(.30, -.62, -.55) * red); base = mix(base, base * vec3(.99, .87, .83), smoothstep(.95, .45, a) * .7);
  vec3 e = room(n, 1., 1., vec3(.62, .40, .33)), e1 = room(n, 1., shade, vec3(.62, .40, .33)); e = mix(e1, e, vec3(.16, .03, .02)) * open_(a, base);      // red light travels furthest inside skin: the border of a shadow glows warm
  e = mix(e, vec3(.99, .925, .915), .42 * hand);      // hands are thin: light comes through them, their shaded side stays rosy and never turns brown
  float light = dot(e, vec3(.33)), face = max(dot(n, see), 0.); vec3 h = normalize(KEY + see), h2 = normalize(FILL + see), c = base * e * 1.06; c *= mix(vec3(1.), vec3(.97, .84, .80), pow(1. - face, 2.5) * .5);
  float rough = clamp(.55 + (t.b - .5) * 1.6 + grain * .5, .15, 1.); c += SUN * rough * shade * a * (.020 * pow(max(dot(n, h), 0.), 12.) + .012 * pow(max(dot(n, h), 0.), 40.)) + SKY * rough * a * (.006 * pow(max(dot(n, h2), 0.), 10.) + .045 * pow(1. - face, 5.));      // a faint, broken sheen; dry skin, not varnish
  if (vNail.x < 5.) {                                       // fingertips are rosier; the nails lie on them, clear and short
    float tip = smoothstep(.35, 1., vNail.y); c = mix(c, c * vec3(1.0, .93, .925), tip * .5);
    vec2 a = vec2(vNail.x / .78, (vNail.y - .70) / .27); float r = pow(pow(abs(a.x), 2.6) + pow(abs(a.y), 2.6), 1. / 2.6), on = smoothstep(1.03, .95, r) * smoothstep(.25, .45, vNail.z), rim = smoothstep(.16, .0, abs(r - 1.02)) * smoothstep(.25, .45, vNail.z);
    vec3 plate = mix(lin(vec3(.960, .745, .735)), lin(vec3(.985, .90, .885)), smoothstep(.62, .82, a.y)) * (.62 + .48 * light); plate += vec3(1.) * (.16 * pow(max(dot(n0, h), 0.), 40.) + .035 * smoothstep(.45, .1, abs(a.x + .25)) * smoothstep(1., .2, abs(a.y)));
    c = mix(c * (1. - .22 * rim), plate, on);
  }
  { vec2 at = (vec2(vOpen.x, -vOpen.y) * 4057.8 + vec2(599.5, 660.5) - vec2(320., 730.)) / vec2(680., 520.); vec2 e = smoothstep(vec2(0.), vec2(.10, .06), at) * smoothstep(vec2(0.), vec2(.10, .16), 1. - at); vec4 paint = texture(uNeck, vec2(at.x, 1. - at.y)); c = mix(c, paint.rgb * mix(.62, 1., smoothstep(0., .7, shade)), paint.a * e.x * e.y * vFront); }      // neck and collarbones as painted for her head
  done(c);
}`;
const RAISED = `
vec3 cloth_(float light) { return mix(mix(lin(vec3(.590, .560, .640)), lin(vec3(.835, .812, .868)), smoothstep(.02, .60, light)), lin(vec3(.962, .950, .978)), smoothstep(.55, 1.08, light)); }
vec3 silk(vec3 c, vec3 n, vec3 see, float shade) {        // a soft gloss that glides along the folds, warm where the light is, and a pearly edge
  vec3 h = normalize(KEY + see), h2 = normalize(FILL + see); float a = max(dot(n, h), 0.), b = max(dot(n, h2), 0.), e = pow(1. - max(dot(n, see), 0.), 2.5); c = mix(c * c * 1.04, c, smoothstep(.25, .80, c.g)); return c * vec3(1.004, .994, .984) + vec3(1., .965, .92) * (.105 * pow(a, 9.) + .085 * pow(a, 34.)) * mix(.35, 1., shade) + vec3(.90, .93, 1.) * .045 * pow(b, 14.) + vec3(.96, .90, 1.) * .06 * e;
}
vec3 gold(vec3 n, vec3 see, float shade) {                // as on her choker's clasp
  vec3 r = reflect(-see, n); float sky = .20 + .34 * smoothstep(-.6, .9, r.y) + 1.15 * smoothstep(.50, .96, dot(r, KEY)) + .50 * smoothstep(.55, .95, dot(r, FILL)) + .22 * smoothstep(.4, .9, dot(r, REAR)); return mix(lin(vec3(.80, .56, .24)), lin(vec3(1., .86, .56)), smoothstep(.3, 1.4, sky)) * sky * mix(.62, 1.08, shade);
}
`;
const TOP = `${RAISED}
in vec3 vEdge; in float vVeil, vArm, vLift; uniform float uDeep;
void main() {
  vec3 n = normalize(vN), see = normalize(cameraPosition - vP); bool inside = uDeep > 0.; if (inside) n = -n; float shade = lit(.014);
  { float d = max(vEdge.y - .010, 0.), k = exp(-d / .030) * smoothstep(-.004, .006, vEdge.y - .010) + .35 * exp(-d / .10), e = .0016; vec3 at = vec3(vEdge.z * 62., vEdge.y * 5., 2.), a2 = vec3(vEdge.z * 135., vEdge.y * 9., 7.); float g = noise(at + vec3(e * 62., 0., 0.)) - noise(at - vec3(e * 62., 0., 0.)) + .45 * (noise(a2 + vec3(e * 135., 0., 0.)) - noise(a2 - vec3(e * 135., 0., 0.))); n = normalize(n + normalize(cross(vec3(0., 1., 0.), n)) * g * k * 1.9); }      // the elastic gathers the cloth into many small folds that run out below it
  float round_ = 0., rim = 0.; if (!inside && abs(vArm) < .5 && vAt.z > 0. && vAt.y < -.50) {      // small pearl buttons down the middle
    vec2 o = vec2(vAt.x - ${MID}, mod(vAt.y + .612, .088) - .044) / .0098; float r = length(o); round_ = smoothstep(1.05, .93, r); rim = smoothstep(1.6, .9, r) * (1. - round_); if (r < 1.) n = mix(n, normalize(vec3(o.x * .92 + n.x * .5, o.y * .92, sqrt(max(1. - r * r * .85, .02)))), round_);
  }
  float sleeve = smoothstep(.0, .6, abs(vArm)), side = smoothstep(.17, .30, abs(vAt.x - ${MID})) * (1. - sleeve), low = smoothstep(-.60, -.86, vAt.y) * (1. - sleeve), high = smoothstep(-.62, -.42, vAt.y) * (1. - sleeve), edge = smoothstep(.0, .05, vEdge.x) * smoothstep(.004, .05, vEdge.y);
  vec3 m = folds(n, (.10 + .95 * low + .45 * high + .30 * side) * (1. - sleeve) * edge), w3 = around3(); m = creased(m, (.16 * (1. - sleeve) + .38 * sleeve) * edge, .34); m = threads(m, .55);
  float dip = (fold_() * (.25 + low + .5 * high) * (1. - sleeve) + .5 * deep_(.34) * sleeve) * edge, a = clamp(mix(vAo, 1., .75 * vLift) * (1. + .34 * dip) + .02, 0., 1.);
  vec3 base = lin(vec3(.952, .950, .955)) * (1. + .10 * (texture(uWeave, vAt.xy * 3.1).b - .5)), c = cotton(normalize(mix(m, n, round_)), see, a, shade, base);
  if (inside) c *= .72;
  c *= 1. - .34 * rim; if (round_ > 0.) { vec3 h = normalize(KEY + see); float f = pow(1. - max(dot(n, see), 0.), 2.); c = mix(c, c * mix(vec3(.985, .965, .96), vec3(.93, .90, .97), f) + vec3(1., .985, .97) * (.42 * pow(max(dot(n, h), 0.), 50.) + .08 * pow(max(dot(n, h), 0.), 8.)), round_); }
  c *= 1. - .26 * clamp(vVeil, 0., 1.);      // the ruffle's shade on the cloth below it
  c *= 1. - .10 * smoothstep(.0035, .0, vEdge.x);      // the edge under the cuff
  done(c);
}`;

// The ruffle below the neckline: plain silk with one thin gold line along its edge.
const RUFFLE = `${RAISED}
in vec3 vStrip;
void main() {
  float t = vStrip.y, sx = vStrip.x; vec3 n = normalize(vN), see = normalize(cameraPosition - vP); if (dot(n, see) < 0.) n = -n;
  { float k = exp(-t / .16), e = .02; float g = noise(vec3((sx + e) * 5., t * 2., 2.)) - noise(vec3((sx - e) * 5., t * 2., 2.)) + .6 * (noise(vec3((sx + e) * 11., t * 3., 7.)) - noise(vec3((sx - e) * 11., t * 3., 7.))); n = normalize(n + normalize(cross(vec3(0., 1., 0.), n)) * g * (k * 1.6 + .30)); }
  float shade = lit(.014); vec3 m = threads(creased(n, .45, .40), .55), c = cotton(m, see, clamp(max(vAo, .45) + .06, 0., 1.), shade, lin(vec3(.958, .955, .960))); c *= 1. - .22 * exp(-t / .035);
  c = mix(c, gold(n, see, shade), smoothstep(.0135, .0095, abs(t - .955)) * smoothstep(.10, .55, vStrip.z)); done(c);
}`;

const SHORTS = `
in vec3 vChart; uniform sampler2D uDenim;
vec3 chart(float k, vec2 at) { at = clamp(at, vec2(.004), vec2(.996)); return texture(uDenim, vec2((k + at.x) / 3., at.y)).rgb; }
void main() {                                              // the pictures' denim, front, side and back; seams and pockets meet at her hips
  vec3 n = normalize(vN), n0 = normalize(vN0), see = normalize(cameraPosition - vP); float shade = lit(.014), across = vChart.x * .5 + .5, deep = vChart.z * .5 + .5, side = smoothstep(.90, .985, abs(n0.x)), rear = step(n0.z, 0.);
  vec3 front = chart(0., vec2(across, vChart.y)), back = chart(2., vec2(1. - across, vChart.y)), flank = chart(1., vec2(deep, vChart.y)), c = mix(mix(front, back, rear), flank, side);
  float g = dot(c, vec3(.3, .59, .11)); vec3 m = n; m = bump(m, vec2(across, vChart.y) * vec2(.62, .535), vec2(0.)); { vec3 da = dFdx(vP), db = dFdy(vP), r = cross(db, n), q = cross(n, da); float d = dot(da, r); m = normalize(max(abs(d), 1e-12) * n - sign(d) * (dFdx(g) * r + dFdy(g) * q) * .010); }      // threads and seams stand up from the cloth
  m = creased(m, .20 * smoothstep(-1.02, -1.10, vAt.y), .60); c = cotton(m, see, clamp(vAo + .02, 0., 1.), shade, min(c * 1.10, vec3(.9)));
  if (!gl_FrontFacing) c *= .35; done(c);
}`;
const TRIM = `${RAISED}
in vec3 vRibbon;
void main() {
  vec3 n = normalize(vN), see = normalize(cameraPosition - vP); float shade = lit(.010); vec3 c = cotton(threads(n, .5), see, clamp(vAo + .10, 0., 1.), shade, lin(vec3(.958, .955, .960)));
  if (vRibbon.x > 50.) { done(gold(n, see, shade) * (1. - .35 * smoothstep(.10, .02, abs(abs(vRibbon.y) - .55)))); return; }
  float edge = smoothstep(.70, .78, abs(vRibbon.y)) * smoothstep(.88, .80, abs(vRibbon.y)); c *= 1. - .10 * edge * (vRibbon.z < 1.5 ? 1. : .5); if (vRibbon.z < .95) c *= 1. - .05 * (sin(vRibbon.x * 260.) * .5 + .5) * smoothstep(.75, .2, abs(vRibbon.y));      // stitched along both edges; the elastic is gathered finely
  done(c);
}`;

// Her fitness band: a woven strap, no screen; a small gold clasp beside the sensor.
const TRACKER = `${RAISED}
in vec3 vChart;
void main() {
  vec3 n = normalize(vN), see = normalize(cameraPosition - vP), along = normalize(cross(n, vec3(.3, 1., .2))); float shade = lit(.010), x = vChart.x, y = vChart.y;
  float fine = smoothstep(1.6, .5, fwidth(y * 700.)), rib = sin(y * 700.), knit = sin(x * 600. + (rib > 0. ? 1.57 : 0.)), edge = smoothstep(.0142, .0158, abs(y));      // ribs along the strap, small stitches across, a firmer woven edge; far away they melt into one soft surface
  n = normalize(n + along * .22 * fine * cos(y * 700.) * (1. - edge));
  float light = .28 + .18 * (n.y * .5 + .5) + .56 * smoothstep(-.5, 1., dot(n, KEY)) * mix(.5, 1., shade) + .12 * max(dot(n, FILL), 0.), rim = pow(1. - max(dot(n, see), 0.), 3.);
  vec3 c = mix(lin(vec3(.70, .36, .46)), lin(vec3(.95, .64, .715)), smoothstep(.30, 1., light)); c *= 1. + fine * (.07 * rib + .06 * knit * rib) * (1. - edge); c *= 1. - .16 * edge * smoothstep(.0142, .0149, abs(y)); c += c * .35 * rim;      // fabric: matt, with a soft fuzz of light at its edge
  c *= 1. - .22 * smoothstep(.0018, .0, abs(abs(x - .042) - .0062));      // the strap goes under the clasp
  if (vChart.z > .5) c = mix(c, gold(normalize(vN), see, shade), smoothstep(.0049, .0040, abs(x - .042)));
  if (vChart.z < .5) c *= .6;
  done(c);
}`;

const BRAID = `
in vec2 vUv; uniform sampler2D uHair;
void main() {                                              // the light of the weave is painted in; what changes is added: shadow, and how the braid has turned
  vec3 n = normalize(vN), n0 = normalize(vN0), see = normalize(cameraPosition - vP); float shade = lit(.016), now = dot(n, KEY), was = dot(n0, KEY); vec3 c = texture(uHair, vUv).rgb * 1.14;
  c *= mix(.62, 1., mix(1., shade, smoothstep(-.2, .3, now))) * (1. + .28 * clamp(now - was, -.7, .7)); vec3 t = normalize(vec3(0., -1., 0.) - n * dot(n, vec3(0., -1., 0.)) + 1e-4), h = normalize(KEY + see); float s = dot(t, h), l = dot(c, vec3(.33)); c += vec3(1., .56, .54) * pow(max(1. - s * s, 0.), 40.) * max(now, 0.) * shade * l * .55; done(c);
}`;
const RING = `
in vec2 vUv;
void main() {                                              // brushed steel with two fine grooves
  vec3 n = normalize(vN), see = normalize(cameraPosition - vP), r = reflect(-see, n); float g = exp(-pow((abs(vUv.y) - .34) / .06, 2.)), sky = .16 + .30 * smoothstep(-.5, .9, r.y) + 1.0 * smoothstep(.55, .95, dot(r, KEY)) + .55 * smoothstep(.75, .98, dot(r, FILL)) + .35 * smoothstep(.5, .9, dot(r, REAR)); sky *= .92 + .08 * noise(vec3(vUv.x * 14., vUv.y * 160., 1.));
  done(vec3(.80, .80, .84) * sky * (1. - .62 * g) * mix(.6, 1., lit(.012)));
}`;

const DEPTH = `precision highp float; in vec3 vP; out vec4 colour; uniform mat4 uLamp; void main() { colour = vec4((uLamp * vec4(vP, 1.)).z * .5 + .5, 0., 0., 1.); }`;

export async function loadBody(renderer, { neck } = {}) {
  const base = import.meta.url, [head, blob] = await Promise.all([fetch(new URL('./body.json', base)).then(r => r.json()), fetch(new URL('./body.bin', base)).then(r => r.arrayBuffer())]);
  const TYPES = { f4: Float32Array, u4: Uint32Array, u2: Uint16Array, u1: Uint8Array, i1: Int8Array }, get = ([at, size, type]) => new TYPES[type](blob, at, size);
  const names = Object.keys(head.bones), rig = new Rig(names, head.bones), B = names.length, C = head.controls, nc = C.count;
  const denim = await new THREE.TextureLoader().loadAsync(new URL('./denim.webp', base).href); denim.colorSpace = THREE.SRGBColorSpace; denim.anisotropy = 8;
  const [crease, weave, skinmap] = await Promise.all(['crease', 'weave', 'bodyskin'].map(async n => { const t = await new THREE.TextureLoader().loadAsync(new URL(`./${n}.webp`, base).href); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; }));
  const flat = head.drape.Q, rope = new Rope(head.rope, get, flat), hair = {}; await Promise.all(['braid', 'braidhairs', 'braidtail'].map(async n => { const t = hair[n] = await new THREE.TextureLoader().loadAsync(new URL(`./${n}.webp`, base).href); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; }));
  const bones = new THREE.DataTexture(new Float32Array(B * 8), B, 2, THREE.RGBAFormat, THREE.FloatType), sheet = new THREE.DataTexture(new Float32Array(nc * 20), nc, 5, THREE.RGBAFormat, THREE.FloatType);
  const shadow = new THREE.WebGLRenderTarget(1024, 1024, { type: THREE.FloatType, format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  const lamp = new THREE.OrthographicCamera(-1.5, 1.5, 1.5, -1.5, .1, 8); lamp.position.set(-.42 * 4 + MID, .62 * 4 - .7, .66 * 4); lamp.lookAt(MID, -.7, 0); lamp.updateMatrixWorld();
  const uLamp = { value: new THREE.Matrix4().multiplyMatrices(lamp.projectionMatrix, lamp.matrixWorldInverse) }, u = { uBones: { value: bones }, uCloth: { value: sheet }, uHead: { value: new THREE.Vector4() }, uBreath: { value: 0 }, uElbow: { value: [new THREE.Vector4(), new THREE.Vector4()] }, uElbowM: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uElbowN: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uNeck: { value: neck }, uDenim: { value: denim }, uCrease: { value: crease }, uWeave: { value: weave }, uSkin: { value: skinmap }, uShadow: { value: shadow.texture }, uLamp, uBow: { value: [new THREE.Vector4(0, 0, 0, 1), new THREE.Vector4(0, 0, 0, 1)] }, uKnot: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uHandA: { value: Array.from({ length: HANDS }, () => new THREE.Vector4()) }, uHandB: { value: Array.from({ length: HANDS }, () => new THREE.Vector4()) }, uUpperA: { value: [new THREE.Vector4(), new THREE.Vector4()] }, uUpperB: { value: [new THREE.Vector4(), new THREE.Vector4()] }, uReach: { value: [new THREE.Vector4(), new THREE.Vector4()] }, ...lamps, uRope: { value: rope.sheet }, uStep: { value: rope.step }, uRide: { value: 1 }, uSlack: { value: 0 }, uTrunk: { value: null }, uLift: { value: new THREE.Vector2() }, uTrunkQ: { value: new THREE.Vector4(0, 0, 0, 1) }, uTrunkT: { value: new THREE.Vector3() }, uTrunkY: { value: new THREE.Vector4(head.outline.low, head.outline.high, head.outline.middle[1], 1) } };
  { const o = head.outline, t = u.uTrunk.value = new THREE.DataTexture(Uint16Array.from(o.reach, THREE.DataUtils.toHalfFloat), o.round, o.rows, THREE.RedFormat, THREE.HalfFloatType); t.wrapS = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; }
  const root = new THREE.Group(), dark = new THREE.Scene(), meshes = {}, EXTRA = { skin: ['in float under; in vec3 nail; in vec2 chart; out vec3 vNail; out vec2 vOpen, vChart; out float vFront, vCalm;', 'vCalm = max(-under, 0.); p -= n * max(under, 0.) * smoothstep(.20, .30, abs(position.x - .0138)) * mix(.016, .036, smoothstep(.15, .60, under));', 'vNail = nail; vChart = vec2(chart.x, chart.y); vOpen = position.xy / (2.8356 - position.z); vFront = smoothstep(.12, .42, dot(normal, normalize(vec3(0., 0., 2.8356) - position))) * smoothstep(-.10, -.03, position.z);', SKIN, THREE.FrontSide], top: [HANG + YIELD + CLEAR + 'in vec3 edge; in float veil; uniform vec2 uLift; out vec3 vEdge; out float vVeil, vArm, vLift;', 'hang(p, n); { vec3 o = p, k = n; ride_(o, k, position, normal); float free = smoothstep(.012, .11, edge.y) * smoothstep(.006, .06, edge.x); p = mix(p, o, free); n = normalize(mix(n, k, free)); } clear_(p); own_(p); yield_(p, n);', 'vEdge = edge; { float up = position.x > .0138 ? uLift.x : uLift.y, side = up * smoothstep(.12, .24, abs(position.x - .0138)); vVeil = veil * (1. - .7 * side); vLift = side; } vArm = arm;', TOP, THREE.DoubleSide],
    ruffle: [HANG + YIELD + CLEAR + 'in vec3 lift, strip; out vec3 vStrip;', 'vec3 l = lift; { vec3 o = position; bend(o, l); } { vec3 o = p; hang(o, l); } hang(p, n); clear_(p); own_(p); p += l; yield_(p, n);', 'vStrip = strip;', RUFFLE, THREE.DoubleSide],
    tracker: ['in vec3 chart; out vec3 vChart;', '', 'vChart = chart;', TRACKER, THREE.DoubleSide],
    shorts: ['in float under; in vec3 chart; out vec3 vChart;', '', 'vChart = chart;', SHORTS, THREE.DoubleSide], trim: [HANG + YIELD + 'in vec3 ribbon; out vec3 vRibbon; uniform vec4 uBow[2]; uniform vec3 uKnot[2];', 'if (ribbon.z > 1.5) { hang(p, n, uSlack); int b = ribbon.z < 2.5 ? 0 : 1; vec3 o = p - uKnot[b]; float k = smoothstep(.004, .075, length(o)); vec4 r = normalize(mix(vec4(0., 0., 0., 1.), uBow[b], k)); p = uKnot[b] + spin(r, o); n = spin(r, n); } yield_(p, n);', 'vRibbon = ribbon;', TRIM, THREE.DoubleSide] };
  for (const [name, m] of Object.entries(head.meshes)) {
    const g = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(m)) k === 'index' ? g.setIndex(new THREE.BufferAttribute(get(a), 1)) : g.setAttribute(k, new THREE.BufferAttribute(get(a), a[3], a[2] === 'i1'));
    if (name === 'top' || name === 'trim' || name === 'ruffle') {                // which arm this bit of cloth hangs on: 1 her left, -1 her right, 0 neither
      const ca = g.getAttribute('ctrlA'), cb = g.getAttribute('ctrlB'), pa = g.getAttribute('pullA'), pb = g.getAttribute('pullB'), on = get(C.side), n = ca.count, arm = new Float32Array(n);
      for (let i = 0; i < n; i++) { let a = 0, w = 0; for (let k = 0; k < 4; k++) { const x = pa.array[i * pa.itemSize + k], y = pb.array[i * pb.itemSize + k]; a += x * on[ca.array[i * ca.itemSize + k]] + y * on[cb.array[i * cb.itemSize + k]]; w += x + y; } arm[i] = w ? a / w : 0; } g.setAttribute('arm', new THREE.BufferAttribute(arm, 1));
    }
    if (name.startsWith('braid')) {
      const uniforms = { ...u, uHair: { value: hair[name] ?? null } }, vertexShader = `${ROPE}in vec2 uv; out vec2 vUv; out vec3 vAt, vN, vN0, vP;\nvoid main() { vec3 p = position, n = normal; vAt = p; vN0 = n; ride(p, n); vN = n; vP = p; vUv = uv; gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); }`.replace('in vec2 uv; ', ''), side = THREE.DoubleSide;
      const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms, vertexShader, fragmentShader: paint_(name) + (name === 'braidring' ? RING : BRAID), side })); mesh.frustumCulled = false; mesh.name = name; root.add(mesh); meshes[name] = mesh;
      if (name !== 'braidhairs') { const cast = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms, vertexShader, fragmentShader: DEPTH, side })); cast.frustumCulled = false; dark.add(cast); } continue;
    }
    const sink = { skin: 'max(under, 0.) * mix(.045, .010, smoothstep(.22, .32, abs(position.x - .0138)))', shorts: 'under * .03', top: 'uDeep + (uDeep > 0. ? 0. : clamp(veil - 1., 0., 1.) * .055)', tracker: '-.003', trim: 'ribbon.z > .5 && ribbon.z < .95 ? -.004 : ribbon.z < .95 ? -.016 : ribbon.z < 1.5 ? -.012 : -.004' }[name] ?? '0.', [decl, move, after, paint, side] = EXTRA[name], vertexShader = `${BEND}${decl}\nvoid main() { vec3 p = position, n = normal; vAt = p; vN0 = n; bend(p, n); ${move} vAo = shaded(p); vN = n; vP = p; ${after} vec4 e = viewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * e; float back = ${sink}; if (uSink > .5 && back != 0.) { e.xyz += normalize(e.xyz) * back; vec4 f = projectionMatrix * e; gl_Position.z = f.z / f.w * gl_Position.w; } }`;      // what lies under the top is moved away in depth only: it can never show through, and nothing changes its place in the picture
    const own = { ...u, uTied: { value: name === 'trim' ? 1 : 0 }, uSink: { value: 1 }, uDeep: { value: 0 } }, flatly = { ...own, uSink: { value: 0 } }, mat = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: own, vertexShader, fragmentShader: paint_(name) + paint, side }), mesh = new THREE.Mesh(g, mat); mesh.frustumCulled = false; mesh.name = name; root.add(mesh); meshes[name] = mesh;
    if (name === 'top') { mat.side = THREE.FrontSide; const inner = mat.clone(); inner.side = THREE.BackSide; inner.uniforms = { ...own, uDeep: { value: .055 } }; const lining = new THREE.Mesh(g, inner); lining.frustumCulled = false; lining.name = 'lining'; root.add(lining); }      // the inner side lies a little deeper, so it only shows where one really looks into the sleeve
    const cast = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: flatly, vertexShader, fragmentShader: DEPTH, side: THREE.DoubleSide })); cast.frustumCulled = false; if (name !== 'braidhairs') dark.add(cast);
  }
  // Live cloth. Every control knows where the top would lie if it only followed her bones; the cloth moves freely around that, weighed down by what gravity does differently in this pose.
  const [P, PV, SB, SW, held, sleeve, side, SK, SN, pairs, len, kind, right, down, leash] = ['position', 'pivot', 'bone', 'share', 'held', 'sleeve', 'side', 'skin', 'skinNormal', 'pairs', 'length', 'kind', 'right', 'down', 'leash'].map(k => get(C[k])), threads = [];
  for (let i = 0; i < len.length; i++) threads.push(pairs[i * 2], pairs[i * 2 + 1], len[i], [2e-7, 2e-5, 1.2e-4][kind[i]]);
  const shown = new Float64Array(nc * 3), goal = new Float64Array(nc * 3), was = new Float64Array(nc * 3), gaps = new Float64Array(nc * 3), dir = new Float64Array(nc * 3), force = new Float64Array(nc * 3), spin = new Float64Array(nc * 4), first = new Float64Array(nc * 4), cloth = new Cloth(P, new Float32Array(threads), held.map(h => 1 - h), { steps: 7, gravity: 0, drag: 2.2, calm: 45, dead: 1, even: true }), dq0 = head.drape.Q; let fresh = true, jump = true;
  const rot = (Q, o, x, y, z, out, k) => { const a = Q[o], b = Q[o + 1], c = Q[o + 2], w = Q[o + 3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x); out[k] = x + w * tx + b * tz - c * ty; out[k + 1] = y + w * ty + c * tx - a * tz; out[k + 2] = z + w * tz + a * ty - b * tx; };
  const tmp = new Float64Array(3), flatQ = new Float64Array(B * 4), flatT = new Float64Array(B * 3), flat0 = new Float64Array(B * 4); dq0.forEach((a, i) => flat0.set(a, i * 4));
  const down_ = [0, -1, 0], HEM = .10;      // which way is down for her (hang.js). Upside down her top hardly slides: it stays tucked where it is
  function follow() {                                       // where every control and the skin below it would be
    for (let i = 0; i < nc; i++) {
      let a = 0, b = 0, c = 0, w = 0, x = 0, y = 0, z = 0, a0 = 0, b0 = 0, c0 = 0, w0 = 0; const f = SB[i * 4] * 4;
      for (let k = 0; k < 4; k++) { const s = SW[i * 4 + k]; if (!s) continue; const j = SB[i * 4 + k], o = j * 4, sg = flatQ[o] * flatQ[f] + flatQ[o + 1] * flatQ[f + 1] + flatQ[o + 2] * flatQ[f + 2] + flatQ[o + 3] * flatQ[f + 3] < 0 ? -s : s, s0 = flat0[o] * flat0[f] + flat0[o + 1] * flat0[f + 1] + flat0[o + 2] * flat0[f + 2] + flat0[o + 3] * flat0[f + 3] < 0 ? -s : s;
        a += sg * flatQ[o]; b += sg * flatQ[o + 1]; c += sg * flatQ[o + 2]; w += sg * flatQ[o + 3]; a0 += s0 * flat0[o]; b0 += s0 * flat0[o + 1]; c0 += s0 * flat0[o + 2]; w0 += s0 * flat0[o + 3]; rot(flatQ, o, PV[i * 3], PV[i * 3 + 1], PV[i * 3 + 2], tmp, 0); x += s * (tmp[0] + flatT[j * 3]); y += s * (tmp[1] + flatT[j * 3 + 1]); z += s * (tmp[2] + flatT[j * 3 + 2]); }
      const n = 1 / Math.hypot(a, b, c, w), n0 = 1 / Math.hypot(a0, b0, c0, w0), o = i * 4, j = i * 3; spin[o] = a * n; spin[o + 1] = b * n; spin[o + 2] = c * n; spin[o + 3] = w * n;
      rot(spin, o, P[j] - PV[j], P[j + 1] - PV[j + 1], P[j + 2] - PV[j + 2], goal, j); goal[j] += x; goal[j + 1] += y; goal[j + 2] += z;
      rot(spin, o, SK[j] - PV[j], SK[j + 1] - PV[j + 1], SK[j + 2] - PV[j + 2], gaps, j); gaps[j] += x; gaps[j + 1] += y; gaps[j + 2] += z;
      // straight down, as the resting pose saw it, carried along into this pose
      const i0 = [-a0 * n0, -b0 * n0, -c0 * n0, w0 * n0]; first.set(i0, o); rot(i0, 0, 0, -1, 0, tmp, 0); rot(spin, o, tmp[0], tmp[1], tmp[2], force, j); { const k = sleeve[i] ? 1 : HEM; force[j] = (down_[0] * k - force[j]) * GRAVITY; force[j + 1] = ((down_[1] + 1) * k - 1 - force[j + 1]) * GRAVITY; force[j + 2] = (down_[2] * k - force[j + 2]) * GRAVITY; }
      rot(i0, 0, SN[j], SN[j + 1], SN[j + 2], tmp, 0); rot(spin, o, tmp[0], tmp[1], tmp[2], dir, j);
    }
  }
  const limbs = []; for (const s of ['L', 'R']) { const a = rig.arm[s], m = s === 'L' ? 1 : -1; limbs.push([rig.i['upperarm02.' + s], a.sh, a.el, .068, .054, m], [rig.i['lowerarm01.' + s], a.el, a.wr, .056, .036, m]); }
  // Her hands as cones: per finger one from the wrist to the knuckle and one on to the middle of the finger, plus the thumb and the forearm.
  const J = head.bones, paws = []; for (const s of ['L', 'R']) { const m = s === 'L' ? 1 : -1, a = rig.arm[s], put = (b0, p0, r0, b1, p1, r1, kind) => paws.push({ i: rig.i[b0 + '.' + s], p: p0, r0, k: rig.i[b1 + '.' + s], e: p1, r1, m, kind });
    put('lowerarm01', a.el, .054, 'lowerarm02', a.wr, .034, 0); for (const f of [2, 3, 4, 5]) { const w = q.lerp(a.wr, J[`finger${f}-1.${s}`].at, .22), k = J[`finger${f}-1.${s}`].at, t = J[`finger${f}-3.${s}`]; put('wrist', w, .030, `finger${f}-1`, k, .029, 1); put(`finger${f}-1`, k, .027, `finger${f}-3`, t.end, .019, 2); } put('metacarpal1', J['metacarpal1.' + s]?.at ?? a.wr, .030, 'finger1-3', J['finger1-3.' + s].end, .021, 1); }
  const paw = paws.map(() => new Float64Array(6)), near = [new Float64Array(4), new Float64Array(4)];
  function hands() {                                        // where they are now, and a ball around each side to skip what is far away
    paws.forEach((h, l) => { rot(flatQ, h.i * 4, ...h.p, paw[l], 0); rot(flatQ, h.k * 4, ...h.e, paw[l], 3); for (let n = 0; n < 3; n++) { paw[l][n] += flatT[h.i * 3 + n]; paw[l][n + 3] += flatT[h.k * 3 + n]; } u.uHandA.value[l].set(paw[l][0], paw[l][1], paw[l][2], off.yield ? 0 : h.r0 + .007); u.uHandB.value[l].set(paw[l][3], paw[l][4], paw[l][5], off.yield ? 0 : h.r1 + .007); });
    u.uTrunkQ.value.set(...flatQ.subarray(trunk * 4, trunk * 4 + 4)); u.uTrunkT.value.set(...flatT.subarray(trunk * 3, trunk * 3 + 3)); u.uTrunkY.value.w = off.clear ? 0 : 1; u.uRide.value = off.ride ? 0 : 1;
    for (const s of [0, 1]) { const a = seg[s * 2]; u.uUpperA.value[s].set(a[0], a[1], a[2], limbs[s * 2][3] + .004); u.uUpperB.value[s].set(a[3], a[4], a[5], limbs[s * 2][4] + .004); const x = Math.min(1, Math.max(0, ((a[4] - a[1]) / (Math.hypot(a[3] - a[0], a[4] - a[1], a[5] - a[2]) || 1) + .80) / .95)); u.uLift.value.setComponent(s, x * x * (3 - 2 * x)); }      // how far each arm is lifted: the folds under it open and their shade goes
    balls(); for (let s = 0; s < 2; s++) u.uReach.value[s].set(...near[s]);
  }
  function balls() {
    for (let s = 0; s < 2; s++) { const N = paws.length / 2, c = near[s]; c.fill(0); for (let l = s * N; l < (s + 1) * N; l++) for (let n = 0; n < 6; n++) c[n % 3] += paw[l][n] / (2 * N); for (let l = s * N; l < (s + 1) * N; l++) for (let n = 0; n < 6; n += 3) c[3] = Math.max(c[3], Math.hypot(paw[l][n] - c[0], paw[l][n + 1] - c[1], paw[l][n + 2] - c[2]) + .075); }
  }
  // Keeps point p outside both hands. own: the side whose sleeve it is on (its own arm doesn't count); into: j-th direction out of her skin, so that cloth on her body is always pressed towards her, never over the hand.
  const off = {};                                           // for tests: switches single collisions off
  function press(p, j, gap, own, out, most, kinds = 0) {
    if (off.press) return;
    const N = paws.length / 2; for (let s = 0; s < 2; s++) {
      if (own === (s ? -1 : 1)) continue; const c = near[s], X = p[j] - c[0], Y = p[j + 1] - c[1], Z = p[j + 2] - c[2]; if (X * X + Y * Y + Z * Z > (c[3] + gap) ** 2) continue;
      for (let l = s * N; l < (s + 1) * N; l++) {
        const h = paws[l]; if (h.kind < kinds) continue; const a = paw[l], x = a[3] - a[0], y = a[4] - a[1], z = a[5] - a[2], t = Math.min(1, Math.max(0, ((p[j] - a[0]) * x + (p[j + 1] - a[1]) * y + (p[j + 2] - a[2]) * z) / (x * x + y * y + z * z))), ox = p[j] - a[0] - x * t, oy = p[j + 1] - a[1] - y * t, oz = p[j + 2] - a[2] - z * t, r = h.r0 + (h.r1 - h.r0) * t + gap, dd = ox * ox + oy * oy + oz * oz; if (dd >= r * r) continue;
        const d = Math.sqrt(dd) || 1e-6, k = out ? ox * dir[j] + oy * dir[j + 1] + oz * dir[j + 2] : -1;
        if (out) { const e = Math.min(most, k + Math.sqrt(Math.max(0, k * k + r * r - dd))); p[j] -= dir[j] * e; p[j + 1] -= dir[j + 1] * e; p[j + 2] -= dir[j + 2] * e; } else { const e = Math.min(most, r - d) / d; p[j] += ox * e; p[j + 1] += oy * e; p[j + 2] += oz * e; }
      }
    }
  }
  limbs.bend = 1e-5; limbs.puff = .018; limbs.hold = 5; limbs.most = .001; limbs.seam = .16; limbs.fold = .3; limbs.hand = .0025; const seg = limbs.map(() => new Float64Array(6)), trunk = rig.i.spine02, trunkAt = [MID, -.66, .055], trunkSize = [.262, .42, .205], tc = new Float64Array(3), tq = new Float64Array(4);
  let part = 0, span = 1 / 60; const solid = [...seg, ...paw, tc], ends = solid.map(a => a.slice()), starts = solid.map(a => a.slice());
  function travel(k) { for (let i = 0; i < solid.length; i++) { const o = solid[i], a = starts[i], b = ends[i]; for (let n = 0; n < o.length; n++) o[n] = a[n] + (b[n] - a[n]) * k; } balls(); }
  const before = (k, h) => {
    part = k; travel(k); { const { v } = cloth, m = 1 / span, top = cloth.slip ?? 1.2; for (let i = 0, j = 0; i < nc; i++, j += 3) { if (held[i]) continue; const x = (goal[j] - was[j]) * m, y = (goal[j + 1] - was[j + 1]) * m, z = (goal[j + 2] - was[j + 2]) * m, a = v[j] - x, b = v[j + 1] - y, c = v[j + 2] - z, d = Math.sqrt(a * a + b * b + c * c); if (d > top) { const f = top / d; v[j] = x + a * f; v[j + 1] = y + b * f; v[j + 2] = z + c * f; } } }      // air holds light cloth back: it can't snap faster than this against her arm
    const { p, v } = cloth; for (let i = 0, j = 0; i < nc; i++, j += 3) { if (held[i]) { p[j] = was[j] + (goal[j] - was[j]) * k; p[j + 1] = was[j + 1] + (goal[j + 1] - was[j + 1]) * k; p[j + 2] = was[j + 2] + (goal[j + 2] - was[j + 2]) * k; } else { const f = h * h * (.25 + .75 * sleeve[i]); p[j] += force[j] * f; p[j + 1] += force[j + 1] * f; p[j + 2] += force[j + 2] * f; } }
  };
  const pull = h => {
    const { p } = cloth; for (let i = 0, j = 0; i < nc; i++, j += 3) { if (held[i]) continue; const k = Cloth.spring(sleeve[i] > 0 ? (off.hold ?? limbs.hold) + 34 * (1 - sleeve[i]) ** 4 : 18, h), f = part; p[j] += (was[j] + (goal[j] - was[j]) * f - p[j]) * k; p[j + 1] += (was[j + 1] + (goal[j + 1] - was[j + 1]) * f - p[j + 1]) * k; p[j + 2] += (was[j + 2] + (goal[j + 2] - was[j + 2]) * f - p[j + 2]) * k; }
    if (tug && tug.by.cloth && tug.k > .001) {      // held by a hand (tug.js): the spot goes along, as far as cloth sewn to her can
      const { list, w, from } = tug.by.cloth, L = tug.last ?? tug, x = L.x + (tug.x - L.x) * part, y = L.y + (tug.y - L.y) * part, z = L.z + (tug.z - L.z) * part, k = Cloth.spring(75 * tug.k, h); for (const i of list) { const j = i * 3, g = m => was[j + m] + (goal[j + m] - was[j + m]) * part, G = [g(0), g(1), g(2)], d = [from[j] + x - G[0], from[j + 1] + y - G[1], from[j + 2] + z - G[2]], n = Math.hypot(...d) || 1e-9, s = STRETCH * Math.tanh(n / STRETCH) / n * w[i], a = k * Math.min(1, w[i] * 2); for (let m = 0; m < 3; m++) p[j + m] += (G[m] + d[m] * s - p[j + m]) * a; } }
  };
  let tug = null; const STRETCH = .34;
  function arms(p, j, gap, only, first) {                   // arms are cones; only: one side's arm; without it the upper arms are left out unless first is set
    for (let l = 0; l < limbs.length; l++) {
      const L = limbs[l]; if (only && only !== L[5]) continue; if (!only && !first && l % 2 === 0) continue;
      const s = seg[l], x = s[3] - s[0], y = s[4] - s[1], z = s[5] - s[2], t = Math.min(1, Math.max(first && l % 2 === 0 ? .3 : 0, ((p[j] - s[0]) * x + (p[j + 1] - s[1]) * y + (p[j + 2] - s[2]) * z) / (x * x + y * y + z * z))), a = p[j] - s[0] - x * t, b = p[j + 1] - s[1] - y * t, c = p[j + 2] - s[2] - z * t, d = Math.sqrt(a * a + b * b + c * c) || 1e-6, r = L[3] + (L[4] - L[3]) * t + gap;
      if (d < r) { const k = Math.min(r - d, first ? rope.most : limbs.most) / d; p[j] += a * k; p[j + 1] += b * k; p[j + 2] += c * k; }
    }
  }
  // The sleeve next to the braid stays on its arm's side of it: when she lifts that arm, cloth slides over the braid and never closes around it.
  function aside(p, j) {
    if (off.aside) return;
    const r = .058, s = seg[2], R = rope.cloth.p, x = s[3] - s[0], y = s[4] - s[1], z = s[5] - s[2], t = Math.min(1, Math.max(0, ((p[j] - s[0]) * x + (p[j + 1] - s[1]) * y + (p[j + 2] - s[2]) * z) / (x * x + y * y + z * z))), ax = s[0] + x * t, ay = s[1] + y * t, az = s[2] + z * t;
    let near = -1, best = .09; for (let i = 6; i < rope.n; i++) { const k = i * 3; let dx = ax - R[k], dy = ay - R[k + 1], dz = az - R[k + 2]; const l = 1 / (Math.hypot(dx, dy, dz) || 1); dx *= l; dy *= l; dz *= l; const ox = p[j] - R[k], oy = p[j + 1] - R[k + 1], oz = p[j + 2] - R[k + 2], h = ox * dx + oy * dy + oz * dz, side = Math.sqrt(Math.max(0, ox * ox + oy * oy + oz * oz - h * h)); if (h > -.30 && h < r && side < best) { best = side; near = i; aside.d = [dx, dy, dz, h]; } }
    if (near < 0 || best >= r) return; const [dx, dy, dz, h] = aside.d, e = Math.min(.012, Math.sqrt(r * r - best * best) - h); if (e > 0) { p[j] += dx * e; p[j + 1] += dy * e; p[j + 2] += dz * e; }
  }
  // Sleeves stay outside of her trunk with the blouse on it, by the measured outline; next to the seam, where sleeve and blouse are one, this fades in.
  const O = head.outline, loose = Float32Array.from(sleeve, s => { const x = Math.min(1, Math.max(0, (s - .12) / .30)); return x * x * (3 - 2 * x); });
  function beside(p, j, much) {
    const o = trunk * 4; rot(back, 0, p[j] - flatT[trunk * 3], p[j + 1] - flatT[trunk * 3 + 1], p[j + 2] - flatT[trunk * 3 + 2], tmp, 0); const x = tmp[0] - O.middle[0], z = tmp[2] - O.middle[1], d = Math.sqrt(x * x + z * z) || 1e-6, y = (tmp[1] - O.low) / (O.high - O.low) * (O.rows - 1); if (y < 0 || y >= O.rows - 1) return;
    const a = (Math.atan2(x, z) / (2 * Math.PI) + 1) % 1 * O.round, i = y | 0, k = (a | 0) % O.round, m = (k + 1) % O.round, f = y - i, g = a - (a | 0), R = O.reach, r = ((R[i * O.round + k] * (1 - g) + R[i * O.round + m] * g) * (1 - f) + (R[(i + 1) * O.round + k] * (1 - g) + R[(i + 1) * O.round + m] * g) * f) + .020 * much - .05 * (1 - much); if (d >= r) return;
    const e = Math.min(.006, r - d) * much / d; rot(flatQ, o, x * e, 0, z * e, tmp, 0); p[j] += tmp[0]; p[j + 1] += tmp[1]; p[j + 2] += tmp[2];
  }
  // Pulled cloth comes forward: her braid is lifted by it and stays on top, it never sinks into the top.
  function over(p, j, w) {
    const t = tug?.by.cloth; if (!t || tug.k < .001 || off.over) return; const c = cloth.p; let sum = 0, z = 0, near = 0;
    for (const i of t.list) { if (sleeve[i] > .5) continue; const k = i * 3, x = c[k] - p[j], y = c[k + 1] - p[j + 1], d = x * x + y * y; if (d > .0196) continue; if (c[k + 2] < p[j + 2] - .16) continue; const g = Math.exp(-d / .0022); sum += g; z += g * c[k + 2]; near = Math.max(near, g); }
    if (near < .02) return; const e = (z / sum + w * 1.05 + .012 - p[j + 2]) * Math.min(1, near * 4); if (e > 0) p[j + 2] += Math.min(e, .012);
  }
  const back = [0, 0, 0, 1], pulled = i => tug?.by.cloth ? tug.by.cloth.w[i] * tug.free : 0;
  function collide(p, j, old, i) {
    if (leash[i] < 5) { const g = m => was[j + m] + (goal[j + m] - was[j + m]) * part, x = p[j] - g(0), y = p[j + 1] - g(1), z = p[j + 2] - g(2), d = Math.sqrt(x * x + y * y + z * z), L = leash[i] + pulled(i) * .05; if (d > L) { const k = 1 - L / d; p[j] -= x * k; p[j + 1] -= y * k; p[j + 2] -= z * k; } }      // sewn to the elastic: close to it the cloth can't wander far
    if (!sleeve[i]) { const d = (p[j] - gaps[j]) * dir[j] + (p[j + 1] - gaps[j + 1]) * dir[j + 1] + (p[j + 2] - gaps[j + 2]) * dir[j + 2]; if (d < .008) { const k = Math.min(.008 - d, .03); p[j] += dir[j] * k; p[j + 1] += dir[j + 1] * k; p[j + 2] += dir[j + 2] * k; } }
    if (side[i] && !off.arms) arms(p, j, .010 + (off.puff ?? limbs.puff) * loose[i], side[i], 0);
    if (side[i] && loose[i] > 0 && !off.beside) beside(p, j, loose[i]);
    press(p, j, .014, side[i], !side[i], limbs.hand); if (side[i] < 0) aside(p, j);
    { const top = (leash[i] < 5 || !sleeve[i] ? limbs.seam : limbs.fold) * (1 + pulled(i) * 7) / 420, f = 1 / 420 / span, x = p[j] - old[j] - (goal[j] - was[j]) * f, y = p[j + 1] - old[j + 1] - (goal[j + 1] - was[j + 1]) * f, z = p[j + 2] - old[j + 2] - (goal[j + 2] - was[j + 2]) * f, d = Math.sqrt(x * x + y * y + z * z); if (d > top) { const k = 1 - top / d; p[j] -= x * k; p[j + 1] -= y * k; p[j + 2] -= z * k; } }      // a fold that tips over does it softly, never within one frame
  }
  const turns = new Float64Array(nc * 4), soft = new Float64Array(nc * 4);
  // A fold that tips right over has no shortest way back: the turn towards it jumps from one side to the other, and the cloth tears open for a few frames.
  // So a patch never turns further than that point (most), and it always gets to its new turn on a smooth way from the one it has.
  const kept = new Float64Array(nc * 4), most = 1.40, free = .95; let anew = true;
  function calm(k, r) {
    const w = Math.min(1, Math.abs(r[3])), a = 2 * Math.acos(w), b = a > free ? free + (most - free) * Math.tanh((a - free) / (most - free)) : a, s = Math.sin(a / 2), f = s > 1e-6 ? Math.sin(b / 2) / s * Math.sign(r[3] || 1) : 1, x = r[0] * f, y = r[1] * f, z = r[2] * f, v = Math.cos(b / 2);
    const d = Math.min(1, kept[k] * x + kept[k + 1] * y + kept[k + 2] * z + kept[k + 3] * v), left = 2 * Math.acos(Math.max(-1, d)), e = anew ? 1 : Math.min(1 - Math.exp(-span * 30), 9 * span / (left + 1e-6)), g = 1 - e;
    const X = kept[k] * g + x * e, Y = kept[k + 1] * g + y * e, Z = kept[k + 2] * g + z * e, W = kept[k + 3] * g + v * e, n = 1 / Math.hypot(X, Y, Z, W); return [kept[k] = X * n, kept[k + 1] = Y * n, kept[k + 2] = Z * n, kept[k + 3] = W * n];
  }
  function turned() {                                      // how each control's patch has turned against the pose it would have without cloth
    const p = shown, o = sheet.image.data, F = (s, i, a, b) => { const e = i * 3, f = a * 3, g = b * 3, x1 = s[f] - s[e], y1 = s[f + 1] - s[e + 1], z1 = s[f + 2] - s[e + 2], x2 = s[g] - s[e], y2 = s[g + 1] - s[e + 1], z2 = s[g + 2] - s[e + 2], x = y1 * z2 - z1 * y2, y = z1 * x2 - x1 * z2, z = x1 * y2 - y1 * x2, n = 1 / (Math.hypot(x, y, z) || 1); return [x * n, y * n, z * n]; };
    for (let i = 0; i < nc; i++) { const j = i * 3, k = i * 4; o[k] = p[j] - goal[j]; o[k + 1] = p[j + 1] - goal[j + 1]; o[k + 2] = p[j + 2] - goal[j + 2]; const r = off.calm ? q.arc(F(goal, i, right[i], down[i]), F(p, i, right[i], down[i])) : calm(k, q.arc(F(goal, i, right[i], down[i]), F(p, i, right[i], down[i]))); o.set(r, (nc + i) * 4); o[(2 * nc + i) * 4] = goal[j]; o[(2 * nc + i) * 4 + 1] = goal[j + 1]; o[(2 * nc + i) * 4 + 2] = goal[j + 2]; turns.set(held[i] ? spin.subarray(k, k + 4) : q.mul(r, Array.from(spin.subarray(k, k + 4))), k); o[(4 * nc + i) * 4] = P[j]; o[(4 * nc + i) * 4 + 1] = P[j + 1]; o[(4 * nc + i) * 4 + 2] = P[j + 2]; }
    for (let round = 0; round < 3; round++) {              // neighbours share their turn: a single patch that has tipped over can't tear a hole into the cloth
      soft.set(turns); for (let t = 0; t < kind.length; t++) { if (kind[t]) continue; const a = pairs[t * 2] * 4, b = pairs[t * 2 + 1] * 4, s = turns[a] * turns[b] + turns[a + 1] * turns[b + 1] + turns[a + 2] * turns[b + 2] + turns[a + 3] * turns[b + 3] < 0 ? -.35 : .35; for (let m = 0; m < 4; m++) { soft[a + m] += s * turns[b + m]; soft[b + m] += s * turns[a + m]; } }
      for (let i = 0, k = 0; i < nc; i++, k += 4) { const n = 1 / (Math.hypot(soft[k], soft[k + 1], soft[k + 2], soft[k + 3]) || 1); for (let m = 0; m < 4; m++) turns[k + m] = soft[k + m] * n; }
    }
    anew = false; o.set(turns, 3 * nc * 4); sheet.needsUpdate = true;
  }
  const bows = head.bows.map(b => ({ ...b, d: null, v: [0, 0, 0] }));
  function swing(dt) {                                     // the bows: soft little pendulums on their knots, kept off the sleeve they lie on; on a lifted arm their weight only pulls them along the sleeve, never into it
    const o = sheet.image.data; bows.forEach((b, k) => {
      const i = b.control, r = q.mul(q.part(Array.from(o.subarray((nc + i) * 4, (nc + i) * 4 + 4)), 1 - u.uSlack.value), q.mul(Array.from(spin.subarray(i * 4, i * 4 + 4)), Array.from(first.subarray(i * 4, i * 4 + 4)))), off = q.turn(r, b.offset), at = [0, 1, 2].map(m => shown[i * 3 + m] + off[m]), out = q.turn(r, b.out), rest = q.turn(r, b.down);
      if (!b.d) { b.d = rest; b.at = at; } const h = Math.max(dt, 1e-3) / 4, ease = 1 - Math.exp(-dt / .05), last = b.pushed ?? [0, 0, 0], pushed = at.map((a, m) => last[m] + ((a - b.at[m]) / Math.max(dt, 1e-3) - last[m]) * ease); b.at = at;      // the knot's speed, eased: uneven frames must not shake the bow
     
      for (let s = 0; s < 4; s++) {
        const lies = Math.max(0, -out[0] * down_[0] - out[1] * down_[1] - out[2] * down_[2]), g = [out[0] * lies + down_[0], out[1] * lies + down_[1], out[2] * lies + down_[2]], goal = [rest[0] * .6 + g[0], rest[1] * .6 + g[1], rest[2] * .6 + g[2]], back_ = Math.max(0, -.30 - b.d[0] * rest[0] - b.d[1] * rest[1] - b.d[2] * rest[2]), near_ = Math.max(0, .20 - b.d[0] * out[0] - b.d[1] * out[1] - b.d[2] * out[2]), a = goal.map((g, m) => (g * 62 + out[m] * near_ * 260 + rest[m] * back_ * 260 - b.v[m] * 7.5 - (pushed[m] - (b.pushed?.[m] ?? pushed[m])) * 3 / Math.max(dt, 1e-3) / 4)); for (let m = 0; m < 3; m++) { b.v[m] += a[m] * h; b.d[m] += b.v[m] * h; }
        let dot = b.d[0] * out[0] + b.d[1] * out[1] + b.d[2] * out[2]; if (dot < .10) { const into = Math.min(0, b.v[0] * out[0] + b.v[1] * out[1] + b.v[2] * out[2]); for (let m = 0; m < 3; m++) { b.d[m] += out[m] * (.10 - dot); b.v[m] -= out[m] * into; } } const n = Math.hypot(...b.d) || 1; b.d = b.d.map(x => x / n); dot = b.v[0] * b.d[0] + b.v[1] * b.d[1] + b.v[2] * b.d[2]; for (let m = 0; m < 3; m++) b.v[m] -= b.d[m] * dot;
      }
      b.restNow = rest; b.outNow = out; b.pushed = pushed; u.uKnot.value[k].set(...at); u.uBow.value[k].set(...q.arc(rest, b.d));
    });
  }
  return {
    bowState: () => bows.map(b => ({ d: b.d, rest: b.restNow, out: b.outNow })),
    bows: () => bows.flatMap(b => b.d ? b.at.map((a, m) => a + b.d[m] * .15) : [0, 0, 0]),      // for tests: where the ends of the bows are
    sewn() { let most = 0; for (let i = 0; i < nc; i++) { const d = Math.hypot(shown[i * 3] - goal[i * 3], shown[i * 3 + 1] - goal[i * 3 + 1], shown[i * 3 + 2] - goal[i * 3 + 2]); if (held[i]) most = Math.max(most, d); else if (leash[i] < 5) most = Math.max(most, d - leash[i]); } return most; },      // for tests: how far the cloth has come off its elastic
    about: i => `${side[i]} ${sleeve[i].toFixed(2)} at ${Array.from(P.slice(i * 3, i * 3 + 3), a => a.toFixed(2))}`,
    firm: held, sleeve, side, hold(i, wide) { const w = new Float64Array(nc), list = []; for (let k = 0; k < nc; k++) { if (held[k]) continue; const d = Math.hypot(P[k * 3] - P[i * 3], P[k * 3 + 1] - P[i * 3 + 1], P[k * 3 + 2] - P[i * 3 + 2]); w[k] = Math.exp(-((d / wide) ** 2)); if (w[k] > .02) list.push(k); } const loose = []; for (let t = 0; t < kind.length; t++) { const a = Math.max(w[pairs[t * 2]], w[pairs[t * 2 + 1]]); if (a > .02) loose.push(t, a); } return { w, list, loose, from: Float64Array.from(shown) }; },      // somebody holds the top at control i
    tug(t, dt) { u.uSlack.value = t?.by?.cloth && tug ? .92 * tug.free : 0; const last = tug?.by.cloth; if (last && last !== t?.by?.cloth) for (let i = 0; i < last.loose.length; i += 2) { const j = last.loose[i]; cloth.soft[j] = kind[j] === 2 ? cloth.bend : [2e-7, 2e-5][kind[j]]; } if (!t || !t.by) { tug = null; return; } t.last = tug && tug.by === t.by ? { x: tug.x, y: tug.y, z: tug.z } : null; t.free = tug && tug.by === t.by ? tug.free + ((t.k > .01 ? 1 : 0) - tug.free) * (1 - Math.exp(-dt * (t.k > .01 ? 12 : 1.6))) : 0; tug = t; if (t.by.cloth) { const { loose: l } = t.by.cloth; for (let i = 0; i < l.length; i += 2) { const j = l[i], b = kind[j] === 2 ? cloth.bend : [2e-7, 2e-5][kind[j]]; cloth.soft[j] = b + l[i + 1] * t.free * (kind[j] === 2 ? 3e-5 : 3e-4); } } },      // where it is held the cloth gives a little, like a knitted one
    down(d, much) { for (let m = 0; m < 3; m++) down_[m] = d[m]; rope.hang(d, much); },
    head, root, rig, off, touch: new Touch(rig, head), meshes, rope, shown, goal, limbs, controls: nc, uniforms: u, cloth,
    // c: controls from rig.js; h: { pitch, yaw, roll, breath } of her head.
    pose(c, dt, h = {}) {
      rig.pose(c); ['L', 'R'].forEach((s, i) => { const A = rig.arm[s], x = Math.min(1, Math.max(0, (c[s].elbow - .8) / 1.3)); u.uElbow.value[i].set(...A.el, x * x * (3 - 2 * x)); u.uElbowM.value[i].set(...unit(add(A.e0, A.f0))); u.uElbowN.value[i].set(...A.n0); }); const d = bones.image.data; rig.Q.forEach((a, i) => { d.set(a, i * 4); flatQ.set(a, i * 4); }); rig.T.forEach((a, i) => { d.set(a, (B + i) * 4); flatT.set(a, i * 3); }); bones.needsUpdate = true;
      u.uHead.value.set(h.pitch ?? 0, h.yaw ?? 0, h.roll ?? 0, 0); u.uBreath.value = h.breath ?? 0; was.set(goal); follow(); if (fresh) { was.set(goal); cloth.p.set(goal); cloth.v.fill(0); cloth.late = 0; fresh = false; anew = true; }
      limbs.forEach((L, l) => { rot(flatQ, L[0] * 4, ...L[1], seg[l], 0); rot(flatQ, L[0] * 4, ...L[2], seg[l], 3); for (let k = 0; k < 6; k++) seg[l][k] += flatT[L[0] * 3 + k % 3]; }); rot(flatQ, trunk * 4, ...trunkAt, tc, 0); for (let k = 0; k < 3; k++) tc[k] += flatT[trunk * 3 + k]; tq.set(rig.Q[trunk]); for (let k = 0; k < 3; k++) back[k] = -rig.Q[trunk][k]; back[3] = rig.Q[trunk][3]; hands(); solid.forEach((a, i) => { starts[i].set(jump ? a : ends[i]); ends[i].set(a); }); jump = false;
      { const k = off.bend ?? limbs.bend; if (k !== cloth.bend) { cloth.bend = k; for (let i = 0; i < kind.length; i++) if (kind[i] === 2) cloth.soft[i] = k; } }
      span = Math.min(dt, 1 / 18); cloth.frame(span, { before, pull, collide }); { const r = 1 - cloth.reached; for (let i = 0; i < shown.length; i++) shown[i] = cloth.p[i] + (goal[i] - was[i]) * r; } turned(); swing(Math.min(dt, 1 / 30)); rope.frame(dt, rig.Q, rig.T, h, (p, j, w) => { arms(p, j, w + .004, 0, 1); press(p, j, w * .8, 0, false, Math.min(.010, rope.most), 1); over(p, j, w); }, travel, tug?.by.rope ? tug : null);
    },
    chest(m) { const i = rig.i.spine01, [x, y, z, w] = rig.Q[i]; return m.compose(new THREE.Vector3(...rig.T[i]), new THREE.Quaternion(x, y, z, w), new THREE.Vector3(1, 1, 1)); },
    shadows() { const old = renderer.getRenderTarget(), colour = renderer.getClearColor(new THREE.Color()), a = renderer.getClearAlpha(); renderer.setRenderTarget(shadow); renderer.setClearColor(0xffffff, 1); renderer.clear(); renderer.render(dark, lamp); renderer.setRenderTarget(old); renderer.setClearColor(colour, a); },
    restart() { fresh = jump = true; rope.fresh = true; bows.forEach(b => { b.d = null; b.pushed = null; b.v = [0, 0, 0]; }); },
  };
}
export { relaxed };
