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
- Hands and cloth folds will be the hardest parts. Treat them like the hair: solid shape first, picture on the front, fine edges last.
