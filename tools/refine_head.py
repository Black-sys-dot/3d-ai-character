"""Peels a generated head into layers and rebuilds a clean skin surface, on Modal.

  modal run tools/refine_head.py::peel --name head-42@20     ray-cast the layers and draw maps
  modal run tools/refine_head.py::clean --out clean-1        rebuild skin, eyes, lashes, neck and choker
"""
import sys
from pathlib import Path

import modal

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
volume = modal.Volume.from_name("desktop-companion-3d", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.12").pip_install("numpy", "scipy", "trimesh", "pillow", "embreex", "opencv-python-headless").add_local_python_source("cap", "clean_head", "hair", "portrait")
app = modal.App("desktop-companion-refine", image=image, volumes={"/vol": volume})

# Ray grid: longitude (0 = straight ahead, + = screen right) by latitude, from a point inside her head.
LON, LAT, STEP = (-125, 125), (-62, 88), .2


def load(name):
    """Mesh turned to face +z, plus its colour texture."""
    import numpy as np, trimesh
    m = trimesh.load(f"/vol/out/{name}.glb", force="mesh", process=False)
    tex = np.asarray(m.visual.material.baseColorTexture.convert("RGB"))
    uv = np.asarray(m.visual.uv)
    v = np.asarray(m.vertices) * (-1, 1, -1)
    return trimesh.Trimesh(v, np.asarray(m.faces), process=False), uv, tex


def sample(tex, uv):
    import numpy as np
    h, w = tex.shape[:2]
    x, y = (uv[:, 0] % 1) * (w - 1), (1 - uv[:, 1] % 1) * (h - 1)
    return tex[np.round(y).astype(int), np.round(x).astype(int)]


def shoot(m, uv, tex, origin, d, layers, far=1.2):
    """Walks every ray inwards from outside, one surface at a time: distance, colour, how much it faces out."""
    import numpy as np, trimesh
    R = np.full((len(d), layers), np.nan, np.float32); C = np.zeros((len(d), layers, 3), np.uint8); N = np.zeros((len(d), layers), np.float32)
    origin = np.broadcast_to(origin, d.shape)
    start = np.full(len(d), far); live = np.arange(len(d))
    caster = trimesh.ray.ray_pyembree.RayMeshIntersector(m, scale_to_box=False)
    for k in range(layers):
        o = origin[live] + d[live] * start[live, None]
        tri = caster.intersects_first(o, -d[live])
        ok = tri >= 0
        live, tri, o = live[ok], tri[ok], o[ok]
        n = m.face_normals[tri]; p0 = m.triangles[tri, 0]
        den = np.einsum("ij,ij->i", n, -d[live]); den[np.abs(den) < 1e-9] = 1e-9
        s = np.einsum("ij,ij->i", p0 - o, n) / den
        p = o - d[live] * s[:, None]; r = np.einsum("ij,ij->i", p - origin[live], d[live])
        good = (r > .02) & (r < start[live] + 1e-6)
        live, tri, p, r, den = live[good], tri[good], p[good], r[good], den[good]
        if not len(live): break
        b = trimesh.triangles.points_to_barycentric(m.triangles[tri], p)
        R[live, k] = r; N[live, k] = -den; C[live, k] = sample(tex, np.einsum("ij,ijk->ik", b, uv[m.faces[tri]]))
        start[live] = r - 2e-4
    return R, C, N


@app.function(cpu=8, memory=32768, timeout=600)
def cast(name: str, centre: tuple, layers: int = 14):
    import numpy as np
    m, uv, tex = load(name)
    lon, lat = np.radians(np.arange(*LON, STEP)), np.radians(np.arange(LAT[1], LAT[0], -STEP))
    lo, la = np.meshgrid(lon, lat)
    d = np.stack([np.sin(lo) * np.cos(la), np.sin(la), np.cos(lo) * np.cos(la)], -1).reshape(-1, 3)
    c = np.array(centre)
    R, C, N = shoot(m, uv, tex, c, d, layers)
    shape = (len(lat), len(lon), layers)
    R, C, N = R.reshape(shape), C.reshape(*shape, 3), N.reshape(shape)
    np.savez_compressed(f"/vol/out/{name}-peel.npz", R=R, C=C, N=N, centre=c)
    volume.commit()
    return maps(R, C, N)


@app.function(cpu=8, memory=32768, timeout=600)
def rebuild(name: str, picture: bytes, out: str, redo: bool):
    import io, time
    import numpy as np, trimesh
    from PIL import Image
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    import cap, clean_head as h, hair as wig, portrait as pic
    t0 = time.time(); say = lambda *a: print(f"[{time.time() - t0:.0f}s]", *a, flush=True)
    volume.reload()
    photo = np.asarray(Image.open(io.BytesIO(picture)).convert("RGB"), np.float32)
    kept, look = Path(f"/vol/out/{name}-skin.npz"), Path(f"/vol/out/{name}-skin.png")
    m, muv, tex = load(name)
    if redo or not kept.exists():                             # the slow part; hair changes don't need it again
        surface, seen = h.head_surface(np.load(f"/vol/out/{name}-peel.npz")); surface = h.fit_jaw(cap.slim(surface)); say("skin surface")
        skin = h.head_texture(surface, photo, seen); say("skin painted")
        s, o, d = h.neck_surface(lambda o, d, k: shoot(m, muv, tex, o, d, k, far=.5)); say("neck surface")
        np.savez(kept, surface=surface, s=s, o=o, d=d); skin.save(look, compress_level=1)
    z = np.load(kept); surface, s, o, d = z["surface"], z["s"], z["o"], z["d"]; skin = Image.open(look).convert("RGBA")
    scene = trimesh.Scene(); h_px, w_px = photo.shape[:2]
    def add(label, v, f, uv=None, nrm=None, colour=(1, 1, 1, 1), tex=None, rough=.6, metal=0., mask=False, blend=False):
        mat = trimesh.visual.material.PBRMaterial(name=label, baseColorFactor=[int(255 * c) for c in colour], baseColorTexture=tex, roughnessFactor=rough,
                                                  metallicFactor=metal, doubleSided=True, alphaMode="BLEND" if blend else "MASK" if mask else "OPAQUE", alphaCutoff=.5 if mask else None)
        g = trimesh.Trimesh(np.asarray(v) * (-1, 1, -1), f, process=False, vertex_normals=None if nrm is None else nrm * (-1, 1, -1))
        g.visual = trimesh.visual.TextureVisuals(uv=uv if uv is not None else np.zeros((len(v), 2)), material=mat)
        g.vertex_normals                                      # smooth shading
        scene.add_geometry(g, node_name=label, geom_name=label)
        say(label, len(f), "triangles")
    v, f, uv = h.head_mesh(surface); add("skin", v, f, uv, tex=skin, rough=.55, mask=True)
    iris = h.eye_picture()
    for label, e in zip(("eyeR", "eyeL"), h.EYES):
        v, f, uv = h.eye_mesh(e); add(label, v, f, uv, tex=iris, rough=.12)
    # The picture's own camera, looking at the generated model and at the clean face.
    vv, uu = np.mgrid[:h_px, :w_px]; ray = np.stack([(uu - h.U0) / h.F, -(vv - h.V0) / h.F, -np.ones(uu.shape)], -1).reshape(-1, 3); cam = np.broadcast_to([0, 0, h.D], ray.shape)
    def look(mesh, rays):
        tri = trimesh.ray.ray_pyembree.RayMeshIntersector(mesh, scale_to_box=False).intersects_first(cam[:len(rays)], rays / np.linalg.norm(rays, axis=1, keepdims=True))
        n = mesh.face_normals[tri]; den = np.einsum("ij,ij->i", n, rays); den[np.abs(den) < 1e-9] = 1e-9
        t = np.einsum("ij,ij->i", mesh.triangles[tri, 0] - cam[:len(rays)], n) / den
        z = np.where(tri >= 0, h.D - t, np.nan); return tri, cam[:len(rays)] + rays * t[:, None], z
    raw = look(m, ray)[2].reshape(h_px, w_px)
    fv, ff, fuv = h.head_mesh(surface); fm = trimesh.Trimesh(fv, ff, process=False)
    tri, pt, fz = look(fm, ray); hit = np.isfinite(fz); rgb = np.zeros((len(ray), 3), np.float32)
    bc = trimesh.triangles.points_to_barycentric(fm.triangles[tri[hit]], pt[hit]); fuv_hit = np.einsum("ij,ijk->ik", bc, fuv[ff[tri[hit]]])
    rgb[hit] = sample(np.asarray(skin)[..., :3], fuv_hit)
    np.savez_compressed(f"/vol/out/{out}-split.npz", raw=raw.astype(np.float32), rgb=rgb.reshape(h_px, w_px, 3).astype(np.uint8), z=fz.reshape(h_px, w_px).astype(np.float32), surface=surface.astype(np.float32))
    def keep_out(path, lift):                                       # no lock may cut into her face
        c = path - h.CENTRE; r = np.linalg.norm(c, axis=1)
        lon, lat = np.degrees(np.arctan2(c[:, 0], c[:, 2])), np.degrees(np.arcsin(c[:, 1] / r))
        need = h.at(surface, lon, np.clip(lat, -60, 87)) + lift
        push = np.where(lat > -58, np.maximum(need - r, 0), 0)
        push = np.maximum(push, gaussian_filter1d(maximum_filter1d(push, 7), 2.5))         # ease in, no ledge
        return path + c / r[:, None] * push[:, None]
    tube = h.neck_tube(s); layers, comp, part = pic.split(photo, raw, rgb.reshape(h_px, w_px, 3), fz.reshape(h_px, w_px), h.front_depth(tube), keep_out); say("picture split into layers")
    shots = {"comp": comp}
    for label, (al, c, z_) in layers.items():
        v, f, uv, img = pic.sheet_mesh(al, c, z_); add("photo-" + label, v, f, uv, tex=img, blend=True)
        shots[label] = c * al[..., None] + 120 * (1 - al[..., None])
    n, w = tube.shape[:2]; gy, gx = np.mgrid[:n, :w]
    add("neck", tube.reshape(-1, 3), h.sheet(tube, False), np.stack([(gx + .5) / w, 1 - (gy + .5) / n], -1).reshape(-1, 2), tex=h.neck_texture(tube, part["bare"]), rough=.55)
    for label, (v, f, uv, img) in zip(("choker", "chokerstone"), h.choker_mesh(tube, photo)): add(label, v, f, uv, tex=img)
    ramp = wig.picture_colours(photo); say("hair colours", ramp.round().astype(int).tolist())
    strands, whole = wig.strands(photo), wig.strands(photo, ragged=False)
    for label, side in (("earR", -1), ("earL", 1)):
        v, f, uv, img = h.ear_mesh(side); add(label, v, f, uv, tex=img)
    v, f, uv, nrm, img = cap.build(photo, part["known"], part["form"]); add("cap", v, f, uv, nrm, tex=img, mask=True)
    v, f, uv, nrm = wig.hair(keep_out)["flyaways"]; add("flyaways", v, f, uv, nrm, tex=whole)
    woven, tie = wig.braid()
    for label, (v, f, uv, nrm) in woven.items():
        v = v - (0, 0, .030); f = f[(v[f][..., 1].max(1) < -.138) | (v[f][..., 2].max(1) < -.215)]               # its start stays inside the hair
        add(label, v, f, uv, nrm, colour=(.74, .70, .76, 1), tex=strands if label == "braidtail" else whole, rough=.58, mask=label == "braidtail")
    add("tie", tie.reshape(-1, 3), h.sheet(tie, False), colour=(.35, .07, .11, 1), rough=.7)
    glb = scene.export(file_type="glb"); Path(f"/vol/out/{out}.glb").write_bytes(glb); volume.commit()
    say(f"wrote {out}.glb {len(glb) / 1e6:.1f} MB")
    small = [Image.fromarray(np.asarray(c).clip(0, 255).astype(np.uint8)).resize((480, 525)) for c in shots.values()]
    strip = Image.new("RGB", (480 * 4, 525 * 2), "white")
    for i, c in enumerate(small[:8]): strip.paste(c, (i % 4 * 480, i // 4 * 525))
    b = io.BytesIO(); strip.save(b, "PNG")
    return glb, b.getvalue()


@app.local_entrypoint()
def clean(name: str = "head-42@20", out: str = "clean-1", redo: bool = False):
    glb, tex = rebuild.remote(name, (ROOT / "references/face.webp").read_bytes(), out, redo)
    (ROOT / "models" / f"{out}.glb").write_bytes(glb)
    (ROOT / "renders/refine" / f"{out}-layers.png").write_bytes(tex)
    print("saved", out)


def skinlike(C):
    """Skin is light and only mildly red; her hair is far more saturated."""
    import numpy as np
    c = C.astype(np.float32); hi, lo = c.max(-1), c.min(-1)
    return (hi > 135) & ((hi - lo) / np.maximum(hi, 1) < .36)


def maps(R, C, N):
    import io
    import numpy as np
    from PIL import Image
    def png(a):
        b = io.BytesIO(); Image.fromarray(a).save(b, "PNG"); return b.getvalue()
    out = {"outer": png(C[:, :, 0])}
    front = np.isfinite(R) & (N > .05)
    skin = front & skinlike(C)
    k = skin.argmax(-1); hit = skin.any(-1)
    pick = np.take_along_axis(C, k[..., None, None], 2)[:, :, 0]; pick[~hit] = (20, 60, 160)
    r = np.take_along_axis(R, k[..., None], 2)[..., 0]; r[~hit] = np.nan
    out["skin"] = png(pick)
    lo, hi = np.nanpercentile(r, (2, 98)); g = np.nan_to_num((r - lo) / (hi - lo), nan=0).clip(0, 1)
    out["depth"] = png((g * 255).astype(np.uint8))
    return out


@app.local_entrypoint()
def peel(name: str, centre: str = "0,0.10,0.0"):
    d = ROOT / "renders/refine"; d.mkdir(parents=True, exist_ok=True)
    for k, png in cast.remote(name, tuple(float(x) for x in centre.split(","))).items():
        (d / f"{name}-{k}.png").write_bytes(png)
        print("saved", f"{name}-{k}.png")
