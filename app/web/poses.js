// Places her hands and arms can be in. Found with tools/body/reach.mjs ("palm here, fingers there"); mix them freely, moves.js turns them into movement.
const flat = { thumb: .10, index: .06, middle: .08, ring: .10, pinky: .12, spread: -1.1 }, soft = { thumb: .20, index: .15, middle: .18, ring: .21, pinky: .24, spread: -1.15 }, loose = { thumb: .22, index: .24, middle: .30, ring: .35, pinky: .38, spread: -1.0 };
export const HANDS = { flat, soft, loose, open: { thumb: 0, index: .03, middle: .02, ring: .04, pinky: .06, spread: .55 }, fist: { thumb: .75, index: .95, middle: 1, ring: 1, pinky: 1 }, peace: { thumb: .95, index: .02, middle: .02, ring: .92, pinky: .95, spread: .6 }, point: { thumb: .55, index: .02, middle: .85, ring: .95, pinky: 1 }, fine: { thumb: .30, index: .34, middle: .22, ring: .16, pinky: .10, spread: .2 } };
const arm = (out, up, fwd, roll, elbow, twist, wristUp, wristSide, hand) => ({ out, up, fwd, roll, elbow, twist, wristUp, wristSide, spread: 0, shrug: 0, ...hand });
export const ARMS = {
  side: arm(.34, -.93, .04, 0, .34, .18, 0, 0, soft),
  wave: arm(.904, -.339, .262, -1.27, 2.199, .305, .069, .10, HANDS.open),
  paw: arm(.378, -.882, .283, -.35, 2.32, .86, .24, .25, { thumb: .10, index: .07, middle: .09, ring: .11, pinky: .14, spread: -.30 }),      // hands up beside her chin, palms to you, elbows down
  hip: arm(0.659, -0.555, -0.508, 1.131, 1.863, -0.617, 1.034, -0.047, { thumb: 0.3, index: 0.228, middle: 0.203, ring: 0.161, pinky: 0.06, spread: -2 }),      // palm flat on the hip bone, wrist bent, elbow out: fitted to the real surface of her hand and jeans (tools/body/hipfit.mjs)
  chin: arm(0.174, -0.79, 0.588, 0.462, 2.45, -0.41, 0.192, -0.109, { thumb: .15, index: .38, middle: .55, ring: .70, pinky: .75 }),
  support: arm(0.61, -0.787, 0.091, 0.754, 1.997, -0.3, -0.18, 0.169, loose),
  foldL: arm(0.177, -0.679, 0.713, 1.028, 1.891, -0.663, -0.028, -0.076, { thumb: 0.15, index: 0.21, middle: 0.23, ring: 0.25, pinky: 0.26, spread: -1.9 }),      // crossed properly, both arms solved together (tools/body/foldfit.mjs): this one on top, its hand resting on the other upper arm
  foldR: arm(0.056, -0.813, 0.579, 1.23, 1.72, -0.765, -0.387, 0.4, { thumb: 0.35, index: 0.164, middle: 0.199, ring: 0.234, pinky: 0.269, spread: -1.9 }),      // underneath, its hand tucked in behind the other elbow
  roundR: arm(.631, -.774, .051, .594, 1.718, .607, -.324, .033, soft),      // on the way between her hip and the fold: her right hand goes round in front of her braid,
  acrossR: arm(.422, -.803, .422, .833, 1.59, -.147, -.314, -.017, soft),      // then across, still clear of it (tools/test/braidpath.mjs)
  mouth: arm(0.178, -0.283, 0.943, 0.051, 2.381, -1.302, 0.355, 0.024, soft),
  hair: arm(0.576, 0.146, 0.805, -0.736, 2.45, -0.112, 0.421, -0.267, { ...soft, spread: 0 }),
  braid: arm(.497, -.867, .043, .278, 2.352, -.788, -.338, -.047, HANDS.fine),
  front: arm(0.446, -0.834, 0.325, 0.998, 1.515, -0.168, -0.356, -0.005, soft),
  frontR: arm(0.426, -0.901, 0.083, 0.984, 1.605, -0.218, -0.205, 0.208, soft),
  overhead: arm(0.529, 0.847, 0.052, -1.519, 1.309, -0.761, 0.091, 0.064, loose),
  peace: arm(0.75, -0.553, 0.363, -0.827, 2.391, 0.632, 0.167, 0.22, HANDS.peace),
  heartL: arm(0.36, -0.908, 0.298, 0.545, 2.222, 0.107, 0.643, -0.159, flat),
  heartR: arm(0.36, -0.908, 0.298, 0.545, 2.222, 0.107, 0.643, -0.159, flat),
  guard: arm(0.279, -0.917, 0.285, 0.111, 2.165, 1.182, 0.609, 0.153, HANDS.open),
};
