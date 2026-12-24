"""Weaves her long braid on Modal (about a cent):   modal run tools/body/braid_modal.py    build/braid-line.json -> build/braid.npz"""
from pathlib import Path
import modal
ROOT = Path(__file__).resolve().parents[2] if len(Path(__file__).resolve().parents) > 2 else Path("/"); volume = modal.Volume.from_name("desktop-companion-3d")
image = modal.Image.debian_slim(python_version="3.12").pip_install("numpy==2.2.6", "scipy==1.15.3", "pillow==11.2.1", "trimesh==4.6.8", "opencv-python-headless==4.11.0.86"); app = modal.App("desktop-companion-braid", image=image, volumes={"/vol": volume})


@app.function(cpu=4, memory=12288, timeout=300)
def weave(files: dict[str, bytes]) -> bytes:
    import subprocess, sys
    for f, data in files.items(): p = Path("/work") / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    subprocess.run([sys.executable, "tools/body/braid.py", "line.json", "out.npz", "/vol/build"], cwd="/work", check=True); return Path("/work/out.npz").read_bytes()


@app.local_entrypoint()
def main():
    files = {str(p.relative_to(ROOT)): p.read_bytes() for p in [*(ROOT / "tools").glob("*.py"), ROOT / "tools/body/braid.py"]}; files["line.json"] = (ROOT / "build/braid-line.json").read_bytes(); (ROOT / "build/braid.npz").write_bytes(weave.remote(files))
