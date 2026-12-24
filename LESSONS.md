# Lessons from building her

What went wrong, why, what fixed it, and how to spot it early. Read this before starting a new body part.
Kept up to date while working: every new problem goes in when it is found, and its fix when a check has confirmed it.

## The short version

1. **Start from the picture, not from imagination.** Every part that looks real has the reference picture's own pixels on its front. Parts invented by code looked like plastic.
2. **Geometry gives the shape, the picture gives the skin and hair, single strands give the edges.** One of the three alone always looked wrong.
3. **Fill in only what the picture hides**, and take the colours for it from the nearest clean skin or hair.
4. **Look at every change from many angles, moving, and with the eyes shut.** Most faults did not show from the front.
5. **Find the guilty layer before fixing.** Switch layers off one at a time and photograph again. Guessing cost the most time.

## Methods that failed

| Method | What happened | Use instead |
|---|---|---|
| Sculpting the face from formulas | A mask-like face that did not resemble her | Project the close-up picture onto a head shape |
| Ready-made image-to-3D models | Melted face, hair as one lump, blurred texture | At most a rough guide for depth |
| One texture for the whole head | Blurry hair, stretched sides | Separate layers: skin, eyes, fringe, locks, side hair, braid, cap |
| Flat picture layers only | Good from the front, paper-thin when she turns | Picture in front, solid strands behind it, blended where they meet |
| Mirroring hair colour from above to hide the brow in the fringe | A zigzag pattern on the tips | Tone from the same lock higher up, plus the tip's own fine detail |
| Pushing the jaw far down and inwards to close a gap | Lumps and slivers under the chin | A small, smooth extension (`whole_jaw`) |
| Filling the throat with an average or limited colour | Grey, dead-looking skin | A calm tone fitted to clean throat skin only |
| Adding full shine on top of the picture | Light counted twice, because the picture already holds its own light; looks like plastic | Add only the difference between her resting pose and now |
| Separate thick locks laid on the back of the head | They looked like fat fingers, however softly they were shaded | One continuous sheet of hair from the parting to the knot, with thin partings (`sheet_of`) |
| Stretching the front picture round the sides of face and neck | Brown patches, because the shade beside her hair went round with it | The picture only where it faces the viewer; elsewhere a clean tone shaded by position (`neck_tone`) |
| Correcting colours again and again on a badly built part | Each fix showed the next seam | After the second correction of the same place, rebuild the shape itself |
| Image generator for new references | The service blocked her pictures | The user's own reference sheet: front, side, back, close-up |

## Problems and fixes

### Face and eyes

| Seen | Cause | Fix | Spot it early |
|---|---|---|---|
| Eyes could not follow the mouse | They were painted on the face | Real eyeballs behind the lids | Look far left and right |
| Eyes did not close fully | Lids only stretched the open-eye skin | Shut lids and lashes painted separately, faded in late in the blink (`tools/lids.py`) | Photograph 9 stages of one blink |
| Light line between shut lids | Eyes shrank away and the skin had a slit | Skin forced solid there, eyes darkened as the lids meet | Zoom in at 80 to 100% shut |
| Reddish stubs above the lashes | Ends of the fringe left in the skin picture | The whole face is painted clean once (`tools/skin.py`) | Hide the fringe layer and look |
| Face looks rough next to sharp hair | The face came from a small, compressed picture; the hair had been redrawn sharp | Face skin cleaned, lips, nostrils and lashes sharpened, brows drawn as hairs, fine pores (`tools/skin.py`) | Improve one part, then compare it with its neighbours |
| Half an eyebrow, or a patch with a visible edge | A painted layer stopped in the middle of a feature | Layer edges only on plain skin or under hair | Show the painted layer alone on green |
| Glint in the eye moved with the gaze | It was painted on the eyeball | Drawn live, so it stays with the light | Move the eyes while the head is still |
| Eyebrow colour on the hair tips | The picture's brow shines through the hair, and was cut out with it | Hair colour carried down from above the brow (`clean_fringe`) | Show the fringe alone on a green background |

### Ears

| Seen | Cause | Fix | Spot it early |
|---|---|---|---|
| Ears floating or not connected | They were placed beside the head | Front edge laid down on the cheek, back joined to the head | Turn 17 degrees each way, then 90 |
| Ears too long and too far out | Size guessed from the front only | Sculpted from the side picture, width from the close-up | Compare with the side picture |
| Skin pieces beside the front locks | Front edge of the ear peeks out past the lock | Hidden from the front, shown from the side | Zoom on both temples |

| Far ear leaves a loose slice between lock and cheek at small turns | It was pushed inwards as a whole | It folds around the line where it is attached and is hidden from the cheek outwards | Turn by 3, 5, 7, 10 and 14 degrees both ways, not only fully |

| Front edge of the ear torn at 24 to 35 degrees | The rule that hides it from the front stayed on too long | The rule ends just past her largest turn | Look a bit beyond the angles she can reach |

| Inside of the ear shows from the front | Ears stand out about 45 degrees to match the picture, so a small head turn opens them like a dish | The ear that turns towards the viewer lies back against the head (in `her.js`), and stands as sculpted from the side | Turn 17 degrees each way and look only at the ears |

### Hair

| Seen | Cause | Fix | Spot it early |
|---|---|---|---|
| Blurry hair | Picture stretched, low resolution | Single strands wearing the picture's colours | Zoom to 100% |
| Flat combed stripes on the sides | Regular strands of equal width and light | Clumps, uneven width, darker gaps between | Look at the lock from the side |
| Too many frizzy stray hairs | Too much random bend | Fewer, straighter hairs with fine tips | Look at the outline against a plain background |
| Hair bending oddly round the choker | Hanging hair twisted along with the neck | Hanging hair swings from where it leaves the head and never twists | Turn the head while filming |
| Braid stiff and flat from behind | Three smooth tubes with painted shade | Each section made of 13 smaller locks, shade worked out where sections press together (`plait`) | View at 180, 150, 120 and 90 degrees |
| Braid looks cut into pieces | Small locks with dark gaps between them, and short dark streaks from too much hair contrast | One full body under the locks of each section, wider overlapping locks, softer grooves | View at 35, 60 and 130 degrees, zoomed in |
| Pointed flap at the top of the braid | The picture's weave has longer turns than the 3D one, and the picture layer ended in the middle of it | 3D weave stretched to match, picture faded in over 100 rows | Show the braid with and without the picture layer |
| Braid sliced off by the side hair | It ran through the lower edge of the hair | Braid laid lower. Squeezing the hair upwards instead tore it | Turn 12 degrees, look beside the neck |
| Braid and back hair come apart when she turns | How far a spot moved depended on its height, so the knot moved less than the hair it is tied to | Movement depends on the distance from the knot: the knot turns fully with the head, the swing starts further down | Turn her head while looking from behind (`view` with `headYaw`) |
| Kink in the braid during a fast turn | The delay was unlimited and began abruptly | Delay limited and faded in along the braid | Photograph 8 frames into a full turn |
| Hairs do not join the braid | All locks ended at one point and the braid began with cut ends | Locks keep their order round the head, run into a throat round the braid's start and on into the weave (`gathers`) | Close-up of the knot from behind, with and without the loose hairs |
| Kinks and crossings where hair runs to the knot | Every lock searched its own shortest way, some through the head | Keep the order, push out of the head, smooth along the lock, print the bend angles | Bends over 60 degrees in the build log |
| Braid sits like a collar from the side | The knot sat at the back of the skull | Hair drawn in towards the neck below the ears (`tuck`), braid laid 5 cm above the shoulder skin, measured on the body | Compare with side.webp at 90 degrees |
| Visible line where a new hair layer starts | It started in the middle of the head | It starts at the parting; at the sides it begins hair by hair | View from behind at 100% |
| Braid grain looks like wood | Real hair picture on solid locks wobbles | Straight fine threads with only a little of the real hair (`threads`) | Zoom on one section |
| Dark strokes high up beside her left ear | A shade meant for the start of the braid had no upper limit, so it also darkened loose strands on the other side of her head | Every painted shade gets limits in height, width and depth | Hide the hair layers one at a time (`check_live.py MODEL OUT SIZE LAYER`); the layer that makes the fault vanish is the cause |
| Marbled, blotchy nape and a red patch | Large dark and red patches stretched over the cap | Large patches evened out, single hairs kept (`calm_cap`) | Hide the locks and look from behind |

### Neck and choker

| Seen | Cause | Fix | Spot it early |
|---|---|---|---|
| Cuts and seams on the neck | Several skin pieces with different light | One painted skin over all of them (`tools/neck.py`) | Look up, look down, turn |
| Neck looks wrong when the head turns | Neck and choker stood still, and the head turned around a point too far back | Neck twists along, turning point moved forward | Turn 17 degrees each way |
| Grey patches under the jaw | Shade beside the hair was carried on as if it were skin | Only clean throat skin is used as the source | Look at the painted picture by itself first |
| Notches along the jaw | The head and the underside of the jaw ended at different places | One smooth jaw edge (`whole_jaw`) | Look up, and turned 35 degrees |
| Jagged shoulder straps | Straps cut out of the picture did not meet the ones behind | One continuous band on each side (`straps`) | View at 90, 135 and 150 degrees |
| Hard-edged shade below the ear | The jaw's shadow ended where the painted piece ended | Shadow fades out before the sides | View at 90 degrees |
| No real back of the head under the hair | "The hair covers it" | Skull, nape, jaw underside and neck are one surface with a hairline (`nape_and_neck`); the turn dies away along it | Hide all hair and look at 60 and 90 degrees |
| Neck looks different from the picture | It flared out too early under the strap, and the throat was too dark on the lit side | Laid both pictures over each other at the same scale, then corrected outline and colour by the numbers | Outline in pixels and colours at fixed points, next to the reference |
| Second chin when she turns her head | The skin under the jaw was a flat shelf that dropped below the jaw line, and lighter than the neck | It goes in and up to the throat, then turns down onto the neck; the neck's shade starts right behind the jaw line (`nape_and_neck`) | `headYaw` 0.15 and 0.3 both ways, also looking up, zoomed in on the jaw. A faint line there in a test picture is a fault, not a detail |
| Ear looks detached (came back three times) | Its front edge and lobe were built to stand off her cheek, up to 1 cm; the front lock only hid it | The whole front edge and the lobe lie on her cheek and take its colour (`ear.py`) | Hide the hair and look from 35, 60 and 90 degrees on both sides. Hair hiding a gap is not a fix |
| Rough jaw, two jaw lines, waves | The lower edge followed the cut of a picture and waved up and down before the ear. Solving for the picture's line at every angle was worse: it left a tab beside the chin | One plain curve from chin to ear (`JAW_LINE`), and calmer skin at the sides (`calm_sides`) | Draw the outline in six poses from the finished model first, it takes seconds; then build. Zoom in beside the chin, turned 0.25 both ways |
| Pale strip from the temple down the cheek | The side of the head was one flat colour next to the dark line where the picture's cheek ends | The cheek's colour goes round to the ear in one slow change (`cheeks_round`); lashes are left out when picking the colour | Bare head at 35 and 60 degrees, both sides |
| Corner sticking out of the shoulder line | The smooth neck line ended on a small step in the skin | The smooth line reaches further out, over the step (`shoulder_line`) | Dark background, head turned both ways |
| Choker looked like a necklace, joined at the back | The reference was misread | Plain band behind, clasp in front | Ask what an unclear detail is |

### Body, cloth and braid in motion

| Seen | Cause | Fix |
|---|---|---|
| Cloth and braid trembled on the desktop but not in tests | How far cloth sagged depended on the length of a frame, and real frames are uneven | Cloth and braid run on their own clock with equal small steps (`even` in `cloth.js`), springs don't depend on the step. Always test with `rough` and `mouse` in `tools/test/jitter.py` |
| Cloth jumped when something touched it | A contact pushed a point out all at once, and the push became speed | Pushes are capped per small step and give no speed |
| A fold snapped over within a frame or two | Nothing limits a thin fold that tips over | Speed limit next to the seams and on the blouse (`limbs.seam`); found by printing one point frame by frame |
| Sleeve and arm mixed whenever she bent an elbow | The sleeve was wide and long enough to reach over the elbow, so arm and cloth had to share the same place. Pushing them apart in code was patching | Cut it differently: a short puffed sleeve with a snug cuff on the upper arm (`top.py`). The cuff follows the upper arm only |
| Tangled, dark cloth and holes under raised arms | A ruffle ran over the sleeves: three layers folding into each other | The ruffle ends at the armholes (`ruffle.py`); shade that belongs to hanging arms fades as an arm goes up (`uLift`) |
| Lace, embroidery, gold cords: "too many details" | Detail added instead of quality | Plain silk, one ruffle, one thin gold line, pearl buttons, two bows. What looks rich is the fabric's gloss and clean folds |
| Notch in the elbow | Covered skin is drawn slimmer, and "covered" meant any cloth within 10 cm | Skin past the cuff never counts as covered. Shortening clothes shows faults they used to hide: look at the newly bare skin |
| A check said 0 in every move | It could have been broken | Prove that a check can fail (`deeper` in `check-hands.html`) before trusting its zeros |

- Clothes come first in the plan of a movement: a cut that can't collide beats any collision code.
- Trim (ruffle, bows, cuffs) rides on the live cloth and has no simulation of its own.
- Every cross-section of a sewn band moves as one piece.
- Poses must keep hands clear of the other sleeve; solve that in the pose, not in the cloth.
- In shaders: no derivatives inside a branch; colours stay linear until `sharpen.js`.
- Test each move from start to finish, moves that interrupt each other, and 45 degrees from both sides.
- After a change to body or clothes: `sh tools/body/build.sh` (half a minute), then `tools/test/jitter.py`, `tools/test/hands.py` and `tools/test/desk.sh half x tools/test/menu.py`.
- **Short sleeves looked like dough, in any light.** A falling-cloth run settles into one big slanted lump with a pinch above it. Shape the sleeve on purpose after the drape instead (`tools/body/sleeves.py`): a smooth surface stretched between band, blouse and cuff, with a little air pressure (0.19; 1.0 gives balloons).
- **The user rejected the fully reshaped sleeves** (evenly gathered, narrower). They like the wide puff with its large folds, only cleaner. So refine, never replace: `polish.py` smooths out creases and fills a third of the way towards the smooth puff from `sleeves.py` (.33). At .45 the folds begin to go; at .65 it is a balloon and another style.
- **Show old and new in one picture, same pose, same crop.** That is how the user decides, and it shows at once whether a refinement has become a redesign.
- **Tests made the laptop spike.** Several hidden browsers ran at once without a cap. Run them one at a time, with a limit on the processor.
- **Gathers have to be real folds in the mesh.** Gathers that exist only in the shading disappear as soon as the light changes.
- **Little bars and specks at the armpit were no folds:** the gather pattern counted from a different start on each piece and jumped at the seam. Measure such patterns once around the whole garment.
- **Bows stood up or jerked when an arm was raised:** the cloth point under the knot measured its turn against a neighbour 2 mm away, so tiny shifts read as up to 170 degrees. Use neighbours at least 1 cm away. Speeds taken from uneven frames also need easing.
- **A closer sleeve lets the shoulder muscle through.** Covered skin has to lie well below the cloth, right up to the cuff.
- **Straight edges on a bare shoulder** mean too few points: one finer step of the skin (20,000 to 80,000 points) costs no visible speed.
- Look at new clothes up close, arms down and raised, before calling them done. The full-size picture hid all of these.

### Running on the laptop

| Seen | Cause | Fix |
|---|---|---|
| Ran on the Intel graphics | The system's default choice for windows | Started with the settings for the RTX 4050, then checked in `nvidia-smi` |
| White background | Window was not transparent | Transparent window, page without background |
| A fix seemed to do nothing | The build had failed and the check showed old pictures | Check scripts delete old pictures first and stop if the model is missing |
| Builds failed at random | Two workers edited the same tool during a build | Build from a private copy; one worker per file |
| Memory filling up | `/tmp` is kept in RAM and test pictures piled up | Clear them after each round, build on Modal |

## Order that worked

1. Fix the camera: find the lens and position that make the 3D front match the picture exactly.
2. Cut the picture into layers, and give each its own depth.
3. Build the solid shape behind each layer.
4. Paint what the picture hides.
5. Add single strands and other fine edges.
6. Give each layer its own movement.
7. Check everything below, fix, repeat.

The painted layers depend on each other, so make them in this order: photograph without face paint (`check_live.py ... still`), `skin.py`, photograph with it (`bare`), `lids.py`. After any change to the face, redo the lids too.

## Light

- The picture's own light is soft and even, so she looks flat at rest. Light that is always there is added in `her.js` (strength `uGlow`), next to the light that only follows her movement (`uShine`).
- Brightening the hair as a whole made it pale pink. What works: a narrow band of shine high on the hair, shade below it, and a warm shine colour. Compare the average hair colour with `face.webp` by numbers.
- The face gets no new light shapes, only its own highlights a little wetter. Eyes: dark under the lid, lit from below.
- Slanted streaks on the two gold plates read as a letter N. Keep reflections flat across both.
- Head and body share one set of lamps now (`app/web/studio.js`): a warm lamp in front, a warm and a cool one behind her, gloss, and a little contrast and colour. Setups can be compared with `light` in a shots file. Strong coloured lamps behind her (golden, evening) paint orange and violet stripes into her hair; keep them pale.
- White cloth needs a floor for its shade, otherwise every fold turns into a dark blotch.

## Materials that look real (skin, cotton, denim)

- What looked like plastic was three things: one flat colour, a shiny edge everywhere, and folds that were only light and dark stripes. Less gloss alone does not fix it.
- Real photographs carry it: CC0 skin, cotton and denim in `assets/materials`, turned into small pictures by `tools/body/materials.py`. The skin needs its small colour changes and a dull, broken shine; nails a bit more.
- How much open sky each spot sees is worked out once (`shade.py`) and stored per point. This soft dark in the folds and under edges does more than any lamp.
- White cotton: creases with the same strength in all directions look dirty and marbled. Folds must hang: long and downwards, strong at the waist and neckline, almost none on the chest. The shade must be nearly neutral, a blue one looks like plastic again.
- A picture smaller than a pixel in the window is wasted. In the window 1 mm is about 1 pixel, so work on the folds, not on single threads.
- WebGL allows 16 values per point; the top uses all of them.
- Before writing a picture into `app/web`, check that the name is free: `skin.webp` was already her face.

## Animation (learned from the hi)

- Two poses with a sine between them always look stiff, however smooth the curve is. What makes it alive, in this order: eyes and brows notice first, a breath in and a small shift the other way, the elbow leads while the hand hangs behind it, the hand opens late, head and chest sway against the hand, the smile grows before and stays after.
- Print where the hand goes in centimetres. The old wave turned a joint that moved the hand towards the viewer, not sideways; no still picture showed that. A wave comes from the elbow, and the hand trails it by a quarter swing.
- Swings must differ a little in length and speed, start and die away softly.
- Slow springs swallow quick things: a nod needs its own track (`nod`, `tilt` in `moves.js`), not a wish to `motion.js`.
- On the way down give the arm its own goal and time, or it falls fast and then creeps.
- A smile is one soft arc from corner to corner. Two pulled corners make a V. Cheeks and lower lids must follow, or only the mouth smiles.
- The lips part inside the picture (`lipsPart` in `her.js`), so the opening is sharp although the mesh is coarse; the jaw itself moves in the mesh.

### What the user rejected in the first hi, and what worked

- A big raised arm with a toothy grin looked scary and stiff. What fits her: small, casual, elbows down, closed mouth, full cheeks with blush, calm eyes (`puff` in `her.js`).
- Take a real reference and measure it: how long one wave takes, how far the hands tip, how still the head stays. Guessing cost two rounds.
- Hands that droop or curl on the way up look like claws. Keep wrists nearly straight and fingers open.
- A bent elbow needs a bony point and flat sides (`uElbow` in `body.js`), otherwise the arm bends like a hose.
- Blush: one wide flat oval looks like a painted stripe. Use a small round core plus a wide faint halo, on the round of the cheek. Fullness goes high and forward (beside the nose), not out at the jaw, which only makes the face wide.
- Still pictures of the end pose do not show how it feels. Film the way in and the way out too.

## Sleeves and armpits

- The hand test only sees hands in cloth. Also look at the sleeve against its own arm and her chest, from 45 degrees on both sides.
- Dark spots on a sleeve are not holes: it is her own arm coming through, dark because it is shaded as covered. Hidden skin now lies deeper (`under`).
- Folded arms pressed the upper arm into her chest and left the sleeve no room. Give the pose room first (upper arm further out); no cloth trick replaces that.

## Cloth that folds, hands, looking around

- Torn-looking sleeves in tight folds were two layers of the same cloth cutting through each other. Every fine point followed her bones first and got the live cloth's movement added afterwards: two different rules. Now the loose cloth rides on the live cloth itself (`ride_` in body.js); only near the neckline and cuffs it follows her body.
- Neighbouring patches of cloth share their turn, so one that tips over can't tear a hole.
- Give cloth enough stiffness against bending (`limbs.bend`): few big soft folds instead of many sharp ones that overlap. This also calmed the trembling.
- Colour each layer (outside, inside, sleeve, body) for one test picture. It shows in a minute which layers fight; guessing took hours.
- Look at whole moves close up (arm going up, down, folding), not only at the end pose: the worst folds are in the way back.
- Things drawn nearer to the eye than they are (cuffs, bands) need a tiny amount only, or they show through whatever hangs over them.
- Rough hands: the skin picture is cut at the wrist and round every finger joint, and the two sides had different colours. It now fades out near every cut. The thin line at the last joint came from nail data jumping from "nail" to "no nail"; outside values must be ones that draw nothing when blended.
- Hands in shade turn brown with plain shading; real hands stay rosy because light passes through.
- Looking at the mouse: eyes first, then head, then shoulders, and only now and then. Following it all the time looks like a machine.
- A resting mood is its own layer (`MOOD`): moves switch it off softly and it comes back by itself.
- Dark spots along an outline: the solid shape below is darker than the picture on top. Match its rim to the picture.

## Holding, pulling and patting her

- **One soft value drives everything.** The mouse goes through two soft filters; braid, cloth, arm, head and trunk all follow that one value. Filters per part drift apart and tremble.
- **Anything made from a length has a kink at zero** (how far she is pulled, when the hand changes direction). Smooth it again before it moves a joint: that jump went from 14 to 1.8 mm per frame.
- Letting go needs a ramp, not a switch: fade the hold out and let the return spring come in softly. A strain pulse should be a plain cosine; a cosine of an already eased time is far too sharp.
- **Shade baked under a movable part becomes a black stripe when the part moves.** Bake it with and without the part (both fit in one number, pack.py) and mix by where the part is now (body.js `shaded`).
- When a mesh is stretched locally, everything lying under it has to do the same or stay out: the face's inner lining went through her cheek as flat patches.
- Bows and other small things on cloth: let them follow the place, not the full turn, of the cloth while it is pulled. Otherwise they turn into spikes.
- A cross face needs brows (a V, inner ends down); half-shut eyes alone look tired. Fit a resting hand to the real surface of the clothes (tools/body/hipfit.mjs), not to stand-in shapes.
- A new resting pose changes the start of every move. Look at each move's first half second again: the hand on her hip went straight through the braid until it got a way round the front (moves.js `OFF`).
- hands.py also counts cloth that simply hangs in front of a hand (up to 4 cm). Mark the spots (`mark`) before believing or dismissing a number.
- Following the mouse: any real movement has all her attention until 2.5 s after it stops; her own poses wait. Limit angles softly (tanh): a hard limit pins her eyes for half the screen. Test with tools/test/follow.mjs; the real press, hold and pull with tools/test/pull.py.
- `camera.updateMatrixWorld()` before measuring with a camera that has not drawn yet.
- Start her with `( setsid nohup … & )`; a plain `&` plus `wait` in the same script waits for her forever.

- **Test the mouse with a real mouse.** Calling the grab function from a test passed, but nobody could grab her: a hand drifts more than 9 pixels in a second, and that counted as "move the window". tools/test/real.py now sends real mouse events with a trembling hand through KWin and GTK, on the hidden desktop only.
- Never let two gestures compete over a few pixels. Now the button down for .8 s, or a clear drag, always means "pull"; pulled too far, she comes along.
- A reaction to something that goes on (stroking) must not be a clip of fixed length: hand, face and pose share one end, and every stroke moves it on.
- The window needs room for a pulled arm; empty glass at the sides costs nothing because only she takes the mouse.

## Checks for every new version

- All hair hidden, at 0, 60 and 90 degrees both sides: skull, ears, jaw and neck must look like a real head on their own.
- The braid next to `references/face-back.png` and `side.webp` before a full build. `--back` builds only braid and back hair in about a minute.

- Front view next to the reference picture.
- All round: 0, 40, 90, 120, 150, 180 degrees and the other side.
- Head turned fully left, right, up, down and in the corners, eyes open and shut.
- One blink in 9 stages, also with the head turned.
- Zoom on the places where layers meet: temples, ears, jaw, nape, choker, shoulders.
- `python3 tools/deep_scan.py MODEL OUT holes` (also `turn`, `nod`, `tilt`, `blink`, `braid`): finds holes and sudden jumps on its own. Small jumps listed along the edge of an ear or lock are normal; look at the picture it saves.
- Turning head seen from behind and from the side, still and in the middle of a fast turn.
- Reactions as they really play: `check_live.py ... 'play:poke'` and `'play:pat'`.
- Movement tests, then graphics memory and processor load while she runs.

## For the rest of her body

- Get clean front, side and back pictures at the same height and with the same light first. The lower body needs close-ups, because the full-length sheet is too small to use as skin.
- Measure proportions on the pictures before building.
- Decide the layers before starting: skin, top, straps, shorts, hands, legs, shoes.
- Plan the seams where clothes cover them.
- Where two parts join (hair and braid, neck and head, later arm and shoulder), both must move exactly alike at the join. Let the difference grow with the distance from it.
- A fix that bends a part for one view can break another: after any bend, look at 40, 60 and 90 degrees too.

## Flicker at the armpit, solid head, sulking face

- **Cloth that "attaches and detaches" for a few frames was a drawing fault, not a cloth fault.** The simulated points moved smoothly. The turn of each patch was the *shortest* turn from its resting direction; when a deep fold tips nearly right over, the shortest turn flips to the other side from one frame to the next (160° in one frame). `calm()` in `body.js` keeps each patch below that point and moves its turn smoothly over time: now 4° at most.
- **Measure what is drawn.** Numbers of the simulation were fine while the picture jumped. `check-layers.html` (`tools/check_body.py OUT shots.json SIZE --layers`) counts spots where sleeve, top and skin swap places and back within a third of a second, and prints the biggest turn of a patch per frame.
- **Pull the head, not its surface.** Stretching hair layers over a head that stays put shows what is underneath. The head and its tight hair are one solid piece that turns, tilts and leans further; only the two loose front locks give.
- **Pulled cloth swallows what lies on it.** The braid is lifted by the cloth below it (`over()` in `body.js`).
- **Angry and cute:** open eyes that look at you, chin down, round pink cheeks, a small pout, soft brows. Hard V brows, heavy lids and drooping corners of the mouth read as hate or sadness.

## Hanging from the top edge

- The picture is rolled by the projection (`Hang.picture`), the scene stays upright. So every part only needs one thing: where "down" is for her (`Hang.down`), given to cloth, bows, braid and locks.
- **A soft pull towards the resting place is a hidden force.** Even 5% of the braid's usual pull was as strong as gravity and held its tip up against her head. Upside down it has to be zero.
- The shortest-turn trick fails here again (the braid's tip twisted like a sweet wrapper): each piece takes over the turn of the piece before it.
- Flat picture layers can't fall. Where real strands cover the same place, fade the flat layer and let the strands move.
- Mouse spots, pulls, the look towards the mouse and the clickable areas all have to be turned with the picture (`spot`, `way`, `back`).
- `tools/test/real.py half hang` carries her up with a real mouse, pulls and pats her there and brings her down again. A name that is replaced later in a script is already replaced when its timers run.

## Crossed arms and the huff

- **Two hands floating in front of a belly are not folded arms.** The hand on top has to rest on the other upper arm, the lower hand has to disappear behind the other elbow. Solve both arms together (`tools/body/foldfit.mjs`): each is the place the other rests on.
- **Check a control on both sides.** Finger spread was not mirrored in `rig.js`, so "closed" fanned out her right hand in every pose, and the hip pose had been fitted to that. Print the gaps between fingertips for left and right when a hand looks wrong.
- **An arm must go round the braid, not through it.** `node tools/test/braidpath.mjs MOVE` prints the gap (minus: behind, plus: in front). Crossing from minus to plus at a small distance is a pass-through. `roundR` and `acrossR` lead the hand past it, in and out.
- Order makes a fold believable: breath in, lower arm first, upper arm lifts over and settles, then the shoulders sink. Opening is the same backwards.
- A huff needs beats: breath with puffed cheeks, drop and turn away with shut eyes, a peek, caught, away again. One held pose is not acting.
- Tried without success: freeing vertex data after upload in `body.js` saves no measurable memory (673 against 670 MB) and broke the patting hand. The memory is many small things.

## Her voice and lips
- Voice: ElevenLabs "Auri Cute" (`1jR8l3dNgd4OQs6kxgaF`, `eleven_v4`), chosen by the user. Lines are recorded, not made live. Several lines per take with `[long pause]` between them: one mood per take, cheap (1,000 credits for 43 lines), easy to cut at the silence.
- Chain: `voice/lines.py` (words, take, times) → `modal run tools/voice/listen.py` (when each letter is spoken, about a cent; also what a listener hears, the only way to check words without ears) → `python3 tools/voice/cut.py` (cut, loudness, lip curves) → `app/web/voice/`. A new word needs its sounds in `SAY`.
- Lips are three things: how open, how round, and shut for m/b/p. Loudness alone looks like a puppet. **Judge the opening at her real size**: what looks right close up is 2 pixels on the desktop; it had to be doubled.
- Lips follow the clock of the sound (`ctx.currentTime`), never their own. `tools/test/talk.py` records what really comes out and compares: 20-60 ms ahead of the sound is right.
- A cross face with an open mouth reads as real anger. While she talks: less frown, brows up, the corners of the mouth less down.
- Unpacking all recordings at the start made loading heavy. One at a time in the background, the needed one at once.
- `desk.sh` sends all test sound to a sink nobody hears. Never test sound without that.

## Starting her from the app list
- `python3 tools/install_app.py` writes the entry and icons for this user (`--remove` takes them out). It holds the full path of the project: run it again after moving the folder.
- Never use SIGUSR1 in the app: WebKit suspends its threads with it. A second start talks to the first through a socket in the runtime folder (`only_one`). Test: `WAIT=40 sh tools/test/desk.sh half x tools/test/twice.py`.
