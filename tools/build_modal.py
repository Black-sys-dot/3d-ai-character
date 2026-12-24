"""Runs tools/build.py on Modal, so the laptop stays free. About a cent per build.

  modal run tools/build_modal.py --name NAME [--flags "--keep-cap --keep-split"]    -> models/NAME.glb
"""
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
CACHED = ("skin.npz", "skin.png", "split.npz", "cam.npz", "strands-3072-b.npy")          # made once by refine_head.py; sent the first time only
volume = modal.Volume.from_name("desktop-companion-3d", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.12").pip_install("numpy==2.2.6", "scipy==1.15.3", "pillow==11.2.1", "trimesh==4.6.8", "opencv-python-headless==4.11.0.86")
app = modal.App("desktop-companion-build", image=image, volumes={"/vol": volume})


@app.function(cpu=8, memory=12288, timeout=400)
def build(files: dict[str, bytes], name: str, flags: list[str]) -> bytes:
    import subprocess, sys
    work = Path("/work"); cache = Path("/vol/build"); cache.mkdir(exist_ok=True)
    for f, data in files.items(): (work / f).parent.mkdir(parents=True, exist_ok=True); (work / f).write_bytes(data)
    (work / "models").mkdir(exist_ok=True); (work / "build").symlink_to(cache)
    done = subprocess.run([sys.executable, "tools/build.py", name, *flags], cwd=work); volume.commit()
    if done.returncode: raise SystemExit("build failed")
    return (work / "models" / f"{name}.glb").read_bytes()


@app.local_entrypoint()
def main(name: str, flags: str = "--keep-cap --keep-split"):
    try: there = {Path(e.path).name for e in volume.listdir("/build")}
    except Exception: there = set()
    missing = [f for f in CACHED if f not in there]
    if missing:
        with volume.batch_upload() as up:
            for f in missing: up.put_file(ROOT / "build" / f, f"/build/{f}")
    keep = list((ROOT / "tools").glob("*.py")) + [ROOT / "references" / n for n in ("face.webp", "face-back.png", "side.webp")]
    (ROOT / "models" / f"{name}.glb").write_bytes(build.remote({str(p.relative_to(ROOT)): p.read_bytes() for p in keep}, name, flags.split()))
