"""Builds the character and renders a preview sheet on Modal, off the laptop.

  modal run tools/render_modal.py            build + render into renders/
  modal run tools/render_modal.py --warm     only prepare the image
"""
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.2.6", "scikit-image==0.25.2", "playwright==1.52.0")
    .run_commands("playwright install --with-deps chromium")
)
app = modal.App("desktop-companion-preview", image=image)


@app.function(cpu=8, memory=8192, timeout=240)
def render(files: dict[str, bytes], build: bool, shots: list[str]) -> dict[str, bytes]:
    import subprocess, sys, threading, time
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    if not files:
        return {}
    work = Path("/work")
    for name, data in files.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_bytes(data)
    out, glb = {}, work / "app/web/character.glb"
    t = time.time()
    if build:
        subprocess.run([sys.executable, "tools/build_character.py", str(glb)], cwd=work, check=True)
        out["app/web/character.glb"] = glb.read_bytes()
        print(f"built in {time.time() - t:.0f}s, {glb.stat().st_size / 1e6:.1f} MB")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass

    server = ThreadingHTTPServer(("127.0.0.1", 8000), partial(Quiet, directory=str(work / "app/web")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for shot in shots:
            page = browser.new_page(viewport={"width": 1600, "height": 900})
            page.on("console", lambda m: print("page:", m.text))
            page.on("pageerror", lambda e: print("page error:", e))
            page.goto(f"http://127.0.0.1:8000/preview.html?shot={shot}")
            page.wait_for_function("window.done === true", timeout=90000)
            out[f"renders/{shot}.png"] = page.screenshot()
            page.close()
    print(f"total {time.time() - t:.0f}s")
    return out


@app.function(cpu=8, memory=8192, timeout=240, volumes={"/vol": modal.Volume.from_name("desktop-companion-3d", create_if_missing=True)})
def inspect(files: dict[str, bytes], name: str, flat: bool, view: str = "") -> bytes:
    """Contact sheet of one generated model, read straight from the volume."""
    import shutil, threading
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright

    work = Path("/work")
    for f, data in files.items():
        (work / f).parent.mkdir(parents=True, exist_ok=True)
        (work / f).write_bytes(data)
    shutil.copy(f"/vol/out/{name}.glb", work / "m.glb")
    server = ThreadingHTTPServer(("127.0.0.1", 8000), partial(SimpleHTTPRequestHandler, directory=str(work)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        page = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]).new_page(
            viewport={"width": 1600, "height": 1000})
        page.on("console", lambda m: print("page:", name, m.text))
        page.on("pageerror", lambda e: print("page error:", e))
        page.goto("http://127.0.0.1:8000/poses.html" if view == "poses" else f"http://127.0.0.1:8000/viewer.html?m=m.glb&kind={view or name.split('-')[0]}" + ("&flat=1" if flat else ""))
        page.wait_for_function("window.done === true", timeout=200000)
        return page.screenshot()


@app.function(cpu=4, memory=16384, timeout=240, volumes={"/vol": modal.Volume.from_name("desktop-companion-3d", create_if_missing=True)},
              image=modal.Image.debian_slim(python_version="3.12").pip_install("numpy", "scipy", "trimesh", "pillow"))
def anatomy(name: str):
    """How many separate pieces a generated model has, and where the big ones are."""
    import numpy as np, trimesh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    m = trimesh.load(f"/vol/out/{name}.glb", force="mesh", process=False)
    _, ids = np.unique(np.round(m.vertices, 6), axis=0, return_inverse=True)
    f = ids.ravel()[m.faces]
    n = f.max() + 1
    g = coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(n, n))
    k, lab = connected_components(g, directed=False)
    fl = lab[f[:, 0]]
    count = np.bincount(fl, minlength=k)
    print(name, "verts", len(m.vertices), "faces", len(f), "pieces", k, "| under 200 faces:", (count < 200).sum(), "holding", count[count < 200].sum())
    print("texture", {k: getattr(getattr(m.visual.material, k, None), "size", None) for k in ("baseColorTexture", "metallicRoughnessTexture", "normalTexture")})
    for i in np.argsort(-count)[:14]:
        v = m.vertices[np.unique(m.faces[fl == i])]
        print(f"  {count[i]:7d} faces  x {v[:, 0].min():.2f}..{v[:, 0].max():.2f}  y {v[:, 1].min():.2f}..{v[:, 1].max():.2f}  z {v[:, 2].min():.2f}..{v[:, 2].max():.2f}")


@app.local_entrypoint()
def pieces(name: str):
    anatomy.remote(name)


@app.local_entrypoint()
def models(names: str, flat: bool = True, views: str = ""):
    files = {str(p.relative_to(ROOT / "app/web")): p.read_bytes() for p in (ROOT / "app/web/vendor").rglob("*.js")}
    files["her.js"] = (ROOT / "app/web/her.js").read_bytes(); files["poses.html"] = (ROOT / "tools/poses.html").read_bytes()
    files["viewer.html"] = (ROOT / "tools/viewer.html").read_bytes()
    jobs = [(files, n, f, view) for n in names.split(",") for view in views.split(",") for f in ((False, True) if flat else (False,))]
    for (_, n, f, view), png in zip(jobs, inspect.starmap(jobs)):
        out = ROOT / "renders" / f"{n}{'-' + view if view else ''}{'-clay' if f else ''}.png"
        out.write_bytes(png)
        print("saved", out.name)


@app.local_entrypoint()
def main(warm: bool = False, build: bool = True, shots: str = "sheet,face"):
    if warm:
        render.remote({}, False, [])
        return
    keep = [p for d in ("app/web", "tools") for p in (ROOT / d).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and not (build and p.suffix == ".glb")]
    result = render.remote({str(p.relative_to(ROOT)): p.read_bytes() for p in keep}, build, shots.split(","))
    for name, data in result.items():
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_bytes(data)
        print("saved", name, len(data) // 1024, "KB")
