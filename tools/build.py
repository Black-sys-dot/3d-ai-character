"""Builds her from the cached steps in build/ (made once by refine_head.py), on this laptop in under a minute.

  build.py NAME [--draft]    -> models/NAME.glb (draft: hair painted at half size, for quick looks)
  build.py NAME --back       -> only the braid and the locks at the back anew, the rest from the last full build
"""
import io, pickle, sys, time
from pathlib import Path

import numpy as np, trimesh
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion, gaussian_filter, gaussian_filter1d, maximum_filter, maximum_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cap, clean_head as h, ear, hair as wig, portrait as pic, solid as sol, strands

ROOT = Path(__file__).resolve().parent.parent; CACHE = ROOT / "build"
t0 = time.time(); say = lambda *a: print(f"[{time.time() - t0:.0f}s]", *a, flush=True)
picture = lambda n: np.asarray(Image.open(ROOT / "references" / n).convert("RGB"), np.float32)


# One plait from end to end: gathered behind her right ear, over the shoulder, down. Place and half width; then the way its flat side faces.
WAY = [(-.045, -.045, -.100, .042), (-.084, -.092, -.126, .050), (-.124, -.147, -.126, .053), (-.158, -.189, -.096, .054), (-.174, -.213, -.042, .054), (-.170, -.230, .014, .053), (-.162, -.242, .062, .053)]      # it lies on her shoulder: the middle runs about 5 cm above her skin
FACE = [(-.30, .25, -.92), (-.35, .25, -.90), (-.50, .35, -.80), (-.58, .60, -.55), (-.52, .82, -.15), (-.50, .72, .45), (-.30, .35, .88)] + [(-.12, .15, 1)] * 4


def whole_jaw(skin):
    """One smooth edge for her face from ear to ear, so the jaw line has no notches. Beside the chin it goes a little lower than it was cut; much deeper the underside is lumpy."""
    img = np.asarray(skin.convert("RGBA")).copy(); H, W = img.shape[:2]; n, m = H // 6, W // 6; grid, lon = np.linspace(*h.TEX_LAT, n), np.linspace(*h.TEX_LON, m); full, at = np.linspace(*h.TEX_LON, W), np.linspace(*h.TEX_LAT, H)[:, None]
    order = np.argsort(-grid); face = (np.asarray(Image.fromarray(img[..., 3]).resize((m, n), Image.BILINEAR)) > 128)[order] & (grid[order] < -16)[:, None]; was = np.where(face.any(0), grid[order][n - 1 - face[::-1].argmax(0)], -16.)
    edge = gaussian_filter1d(was - 1.5 * np.exp(-((np.abs(lon) - 25) / 9) ** 2), 3 / abs(lon[1] - lon[0])); keep = h.smooth(62, 54, np.abs(full))[None]; e = np.interp(full, lon, edge)[None]
    a = img[..., 3] / 255.; a = np.where(at < -16, a * (1 - keep) + h.smooth(e - .12, e + .12, at) * keep, a); img[..., 3] = (a * 255).astype(np.uint8); return Image.fromarray(img, "RGBA")


def put_in(scene, label, v, f, uv=None, nrm=None, colour=(1, 1, 1, 1), tex=None, mask=False, blend=False):
    mat = trimesh.visual.material.PBRMaterial(name=label, baseColorFactor=[int(255 * c) for c in colour], baseColorTexture=tex, roughnessFactor=.6, metallicFactor=0., doubleSided=True,
                                              alphaMode="BLEND" if blend else "MASK" if mask else "OPAQUE", alphaCutoff=.5 if mask else None)
    g = trimesh.Trimesh(np.asarray(v) * (-1, 1, -1), f, process=False, vertex_normals=None if nrm is None else nrm * (-1, 1, -1))
    g.visual = trimesh.visual.TextureVisuals(uv=uv if uv is not None else np.zeros((len(v), 2)), material=mat); g.vertex_normals
    scene.add_geometry(g, node_name=label, geom_name=label); say(label, len(f), "triangles")


def main(out):
    photo, back = picture("face.webp"), picture("face-back.png"); z = np.load(CACHE / "skin.npz"); sp = np.load(CACHE / "split.npz"); cam = np.load(CACHE / "cam.npz"); cam = {k: cam[k] for k in cam.files}
    surface, s, skin = z["surface"], z["s"], Image.open(CACHE / "skin.png").convert("RGBA"); scene = trimesh.Scene(); surface = sol.calm_sides(surface)
    add = lambda label, *a, **k: put_in(scene, label, *a, **k)
    iris = h.eye_picture()
    for label, e in zip(("eyeR", "eyeL"), h.EYES): v, f, uv = h.eye_mesh(e); add(label, v, f, uv, tex=iris)
    v, f, uv, img = strands.lashes(); add("lashes", v, f, uv, tex=img)
    add("lining", *sol.lining(surface), colour=(.66, .45, .46, 1))
    def keep_out(path, lift):                                       # no lock may cut into her face
        c = path - h.CENTRE; r = np.linalg.norm(c, axis=1); lon, lat = np.degrees(np.arctan2(c[:, 0], c[:, 2])), np.degrees(np.arcsin(c[:, 1] / r))
        push = np.where(lat > -58, np.maximum(h.at(surface, lon, np.clip(lat, -60, 87)) + lift - r, 0), 0); push = np.maximum(push, gaussian_filter1d(maximum_filter1d(push, 7), 2.5)); return path + c / r[:, None] * push[:, None]
    tube = h.neck_tube(s); saved = CACHE / "split.pickle"
    if "--keep-split" in sys.argv and saved.exists(): layers, comp, part = pickle.loads(saved.read_bytes())
    else: layers, comp, part = pic.split(photo, sp["raw"].astype(float), sp["rgb"].astype(np.float32), sp["z"].astype(float), h.front_depth(tube), keep_out); saved.write_bytes(pickle.dumps((layers, comp, part)))
    say("picture split into layers"); face = np.isfinite(sp["z"]); white = np.max([pic.poly(p) for p in pic.WHITE], 0)
    skin = whole_jaw(sol.temples(sol.shade_skin(skin, surface, photo, face, part["hair"]))); skin, edge_at = sol.skull_edge(skin); v, f, uv = h.head_mesh(surface); add("skin", v, f, uv, tex=skin, mask=True)
    tube_ = tube[tube[:, 0, 1] > -.222]; neck_tex = h.neck_texture(tube_); _, trgb, tz = layers.pop("torso"); vv = np.arange(1312)[:, None]; seen = (part["outline"] > .9) & (vv > 988) & (vv < 1290) & (maximum_filter(part["hair"], 13) < .05) & ~binary_dilation(white > .02, iterations=6) & (np.arange(1199)[None] > 430); trgb = trgb * (1 + (sol.relight(photo, trgb, seen, 9., .58, 1.04) - 1) * (h.smooth(978, 1000, vv) * h.smooth(300, 420, np.arange(1199)[None]) * h.smooth(880, 800, np.arange(1199)[None]))[..., None] * (1 - gaussian_filter((white > .02) * 1., 2))[..., None]); (v, f, uv, img), sweep, over = sol.body(trgb, tz, part["outline"], tube, cam, back, neck_tex, cloth=binary_dilation(white > .02, iterations=14)); add("body", v, f, uv, tex=img); add("bodyneck", *sweep[:3], tex=sweep[3]); add("bodystraps", *over[:3], tex=over[3])
    v, f, uv, img = sol.nape_and_neck(surface, skin, edge_at, tube_); add("neck", v, f, uv, tex=img)
    for side, (l, r, top, deep, rows) in zip("RL", part["tubes"]):
        reach = np.minimum(np.interp(np.arange(1312), *sol.BEHIND), np.where(np.arange(1312) > 760, deep, 1)); top = top - .030 * h.smooth(520, 380, np.arange(1312)); push = sol.drape(surface)
        v, f, uv, img = strands.lock(part["locks"], l, r, top, deep, reach, rows, push, seed=3 + len(side + "x" * (side == "L"))); add("lockstrands" + side, v, f, uv, tex=img)
        mid, w = (l + r) / 2, (r - l) / 2 * .52; v, f, uv, img = sol.lock(part["locks"] * .66, mid - w, mid + w, top - .012, deep * .55, (rows[0] + 20, rows[1] - 330), behind=reach * .72, push=push, fine=np.array([10., 8, 9])); add("lockbody" + side, v, f, uv, tex=img)
    v, f, uv, img = strands.wisps(strands.SIDE_WISPS); add("sidewisps", v, f, uv, tex=img)
    near = lambda k, way: [(u, y, part["tubes"][k][2][y] - 1.0 * part["tubes"][k][3][y]) for u, y in way]; v, f, uv, img = strands.wisps([(near(k, way), count, wide) for k, way, count, wide in strands.LOCK_WISPS], sol.drape(surface), seed=33); add("lockwisps", v, f, uv, tex=img)
    v, f, uv, img = strands.strays(part["tubes"], np.where(np.isfinite(nz := h.front_depth(tube)), np.fmax(nz, tz), tz)); add("lockstrays", v, f, uv, tex=img)
    # One woven braid: from the gathered hair at her nape, round the neck, over the shoulder and down.
    l, r, top, deep, rows = part["braid_tube"]; woven = layers.pop("braid"); low = []
    for y in (1070, 1170, 1260, 1330): y_ = min(y, 1311); z_ = top[y_] - .036; k_ = (h.D - z_) / h.F; low.append((((l[y_] + r[y_]) / 2 - h.U0) * k_, -(y - h.V0) * k_, z_, .052))
    np.save(CACHE / "low.npy", np.array(low)); way = WAY + low
    colours = strands.ramp(part["braid_rgb"], (np.abs(np.arange(1199)[None] - ((l + r) / 2)[:, None]) < ((r - l) / 2 * .8)[:, None]) & (np.arange(1312)[:, None] > 960))
    real = strands.fibres(photo, part); weave = strands.Weave(way, FACE, level=1176); plait, hairs = strands.plait(weave, colours, real); front = strands.front_of(plait[0])
    for label, (v, f, uv, img) in zip(("braid", "braidhairs"), (plait, hairs)): add(label, v, f, uv, tex=img)
    curtain, beside, loose = pic.side_hair(photo, part); layers.update(curtain=curtain, backhair=beside, loose=loose); al, c, z_ = layers['fronthair']; al, c = pic.lock_edges(al, c, part); core = lambda a, k: gaussian_filter(binary_erosion(a > .9, iterations=k).astype(np.float32), 1.6); low_ = h.smooth(520, 600, vv)      # the picture's own hairs lie on the front of the locks and the braid; their edges are strands
    al, c = pic.clean_fringe(al, c, part); calm = strands.middle(al, part['tubes']); beside_ = np.maximum(h.smooth(10, -6, np.arange(1199)[None] - ((part['tubes'][0][0] + part['tubes'][0][1]) / 2)[:, None]), h.smooth(-10, 6, np.arange(1199)[None] - ((part['tubes'][1][0] + part['tubes'][1][1]) / 2)[:, None])); deep_ = np.maximum(h.smooth(560, 700, vv), beside_ * h.smooth(400, 470, vv)); layers['fronthair'] = ((al * (1 - low_) + h.smooth(.12, .80, al) * low_) * (1 - deep_) + calm * deep_, c, z_ + .0015 * low_); layers['braid'] = (pic.body_of(woven[0] * (1 - np.maximum(*[pic.poly(p, 1.) for p in pic.LOCKS])) * np.where((vv < 1000) & (np.arange(1199)[None] > 440), 0, 1)), woven[1], front); layers['braid'] = (layers['braid'][0] * h.smooth(985, 1085, vv - 85 * h.smooth(62, 8, np.arange(1199)[None] - l[:, None])), *layers['braid'][1:]); v, f, uv, img = strands.edge_hairs(layers["braid"][0], front, colours); add("braidedge", v, f, uv, tex=img)
    for label, (al, c, z_) in layers.items(): v, f, uv, img = pic.sheet_mesh(al, c, z_, fine=1 if label == 'torso' else 2); add("photo-" + label, v, f, uv, tex=img, blend=True)
    tube = tube_; n, w = tube.shape[:2]; gy, gx = np.mgrid[:n, :w]
    for label, (v, f, uv, img) in zip(("choker", "chokerstone"), h.choker_mesh(h.neck_tube(s), photo)): add(label, v, f, uv, tex=img)
    for label, side in (("earR", -1), ("earL", 1)): v, f, uv, img = ear.mesh(side, surface, picture("side.webp"), skin); add(label, v, f, uv, tex=img)
    kept = CACHE / "cap.pickle"
    if "--keep-cap" in sys.argv and kept.exists(): made = pickle.loads(kept.read_bytes())
    else: made = cap.build(photo, part["known"], part["form"], back_view=back, cache=CACHE, size=1536 if "--draft" in sys.argv else 3072); kept.write_bytes(pickle.dumps(made))
    v, f, uv, nrm, img = made; img = strands.calm_cap(img); add("cap", strands.tuck(v), f, uv, nrm, tex=img, mask=True)
    known = gaussian_filter((binary_erosion(part["known"], iterations=5) | binary_erosion(beside[0] > .9, iterations=3)).astype(np.float32), 2); keep = dict(scene=scene, form=part["form"], img=img, real=real, colours=colours, known=known)
    (CACHE / "back.pickle").write_bytes(pickle.dumps(keep)); back_hair(out, weave=weave, **keep)


def back_hair(out, scene, form, img, real, colours, known, weave):
    """The locks at the back and every hair that runs with them into the braid."""
    def put(label, made): put_in(scene, label, *made[:3], tex=made[3])
    form = (*form[:2], strands.tuck(form[2]), *form[3:]); whole, locks, flows = strands.gathers(form, img, real, colours, weave); put("braidgatherssheet", whole); put("braidgathers", locks); put("braidgathershairs", strands.lock_hairs(flows)); v, *rest = strands.nape(colours); put("napehairs", (strands.tuck(v), *rest)); on_head, joined = strands.crown(form, img, flows, known); put("capstrands", on_head); put("braidgathersstrands", joined)
    glb = scene.export(file_type="glb"); (ROOT / "models" / f"{out}.glb").write_bytes(glb); say(f"wrote {out}.glb {len(glb) / 1e6:.1f} MB")


def only_back(out):
    """Quick look at the back: everything else as it was in the last full build."""
    keep = pickle.loads((CACHE / "back.pickle").read_bytes()); scene = keep["scene"]; scene.delete_geometry(["braid", "braidhairs"]); weave = strands.Weave(WAY + [tuple(p) for p in np.load(CACHE / "low.npy")], FACE, level=1176)
    for label, made in zip(("braid", "braidhairs"), strands.plait(weave, keep["colours"], keep["real"])): put_in(scene, label, *made[:3], tex=made[3])
    say("braid"); back_hair(out, weave=weave, **keep)


if __name__ == "__main__": (only_back if "--back" in sys.argv else main)(sys.argv[1])
