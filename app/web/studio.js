// The studio light: one set of lamps for her head (her.js) and her body (body.js), laid over the light that is painted in or worked out there.
// A warm lamp in front, two coloured lamps behind her that draw bright edges, gloss, the shade of her head on what lies below it, and the picture's contrast and colour.
import * as THREE from 'three';

const v = (...a) => new THREE.Vector3(...a);
// key: where the front lamp stands; warm / cool: its light side and shade side; left / right: the lamps behind her; mood: contrast, colour, gloss, depth of the shading
export const LIGHTS = {
  studio: { key: v(-.55, .56, .62), warm: v(1.09, 1.025, .965), cool: v(.73, .67, .76), left: v(1.22, .98, .84), right: v(.90, .90, 1.10), mood: [.40, .13, 1.2, 1] },      // the one she wears
  plain: { key: v(-.42, .62, .66), warm: v(1, 1, 1), cool: v(1, 1, 1), left: v(0, 0, 0), right: v(0, 0, 0), mood: [0, 0, 0, 0] },
  soft: { key: v(-.50, .60, .62), warm: v(1.06, 1.02, .98), cool: v(.80, .74, .80), left: v(1, .86, .74), right: v(.80, .84, 1), mood: [.30, .10, .7, .8] },
  golden: { key: v(-.62, .50, .60), warm: v(1.12, 1.03, .92), cool: v(.70, .64, .76), left: v(1.5, 1.02, .62), right: v(.72, .74, 1.15), mood: [.42, .16, 1, 1] },
  evening: { key: v(-.60, .52, .60), warm: v(1.05, .99, .97), cool: v(.60, .55, .74), left: v(1.6, .62, .80), right: v(.55, .78, 1.7), mood: [.50, .18, 1, 1] },
};
export const lamps = { uKey: { value: v(0, 0, 1) }, uWarm: { value: v(1, 1, 1) }, uCool: { value: v(1, 1, 1) }, uLeft: { value: v(0, 0, 0) }, uRight: { value: v(0, 0, 0) }, uMood: { value: new THREE.Vector4() } };
export function light(name) { const l = LIGHTS[name]; lamps.uKey.value.copy(l.key).normalize(); lamps.uWarm.value.copy(l.warm); lamps.uCool.value.copy(l.cool); lamps.uLeft.value.copy(l.left); lamps.uRight.value.copy(l.right); lamps.uMood.value.set(...l.mood); }
light('studio');

// what: how strongly this material takes shading, edge light, gloss, and how sharp its gloss is
export const STUDIO = `
uniform vec3 uKey, uWarm, uCool, uLeft, uRight; uniform vec4 uMood;
vec3 studio(vec3 c, vec3 n, vec3 see, vec4 what) {
  n = normalize(n); see = normalize(see); float front = dot(n, see);
  float k = smoothstep(-.55, .85, dot(n, uKey)), l = dot(c, vec3(.3, .59, .11)), out_ = pow(1. - max(front, 0.), 3.) * smoothstep(-.12, .02, front);      // nothing on surfaces seen from inside
  c *= mix(vec3(1.), mix(uCool, uWarm, k), uMood.w * what.x);
  float a = smoothstep(-.05, .75, dot(n, vec3(-.86, .34, -.38))), b = smoothstep(-.05, .75, dot(n, vec3(.86, .34, -.38)));
  c += (uLeft * a + uRight * b) * mix(vec3(1.), min(c / max(l, .02), vec3(2.2)), .72) * out_ * what.y * (.06 + .80 * sqrt(max(l, 0.)));
  c += uWarm * uMood.z * what.z * pow(max(dot(n, normalize(uKey + see)), 0.), what.w) * (.25 + .75 * k);
  vec3 s = sqrt(clamp(c, 0., 1.)); s = mix(s, s * s * (3. - 2. * s), uMood.x * .5); s = max(mix(vec3(dot(s, vec3(.3, .59, .11))), s, 1. + uMood.y), 0.); return s * s;
}
`;
