"""Turns the reference pictures into 3D models with Pixal3D, on Modal GPUs.

  modal run tools/generate_3d.py::fetch      download the AI models once (CPU machine)
  modal run tools/generate_3d.py::head       head and shoulders from the face close-up
  modal run tools/generate_3d.py::bust       the same, also using the back view
  modal run tools/generate_3d.py::body       full body from front, side and back together
Results land in the Modal volume and in models/raw/.
"""
import json
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
COMMIT = "f7cf38429b0bd264f1995f0f8743a88b1c728b94"
VOL = "/vol"
volume = modal.Volume.from_name("desktop-companion-3d", create_if_missing=True)
env = {"HF_HOME": f"{VOL}/hf", "TORCH_HOME": f"{VOL}/torch", "ATTN_BACKEND": "flash_attn_3", "HF_XET_HIGH_PERFORMANCE": "1"}
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git", "libgl1", "libglib2.0-0", "libgomp1", "libegl1", "libopengl0", "build-essential")
    .pip_install("uv", "huggingface_hub[hf_xet]")
    .run_commands(f"git clone https://github.com/TencentARC/Pixal3D.git /pixal && cd /pixal && git checkout {COMMIT}",
                  "uv venv /py310 --python 3.10 --seed",
                  # MoGe is pinned to the version from when Pixal3D was released; newer ones need a newer trimesh.
                  "cd /pixal && sed -i 's#microsoft/MoGe.git#microsoft/MoGe.git@07444410f1e33f402353b99d6ccd26bd31e469e8#' requirements-hfdemo.txt"
                  " && /py310/bin/pip install -r requirements-hfdemo.txt",
                  "/py310/bin/pip install https://github.com/LDYang694/Storages/releases/download/20260430/utils3d-0.0.2-py3-none-any.whl")
    .env(env)
    .add_local_file(str(ROOT / "tools/pixal_worker.py"), "/worker.py")
)
app = modal.App("desktop-companion-3d", image=image, volumes={VOL: volume})
MODEL = f"{VOL}/pixal"


@app.function(cpu=8, memory=16384, timeout=1800)
def download():
    from huggingface_hub import snapshot_download
    snapshot_download("TencentARC/Pixal3D", local_dir=MODEL, max_workers=16)
    for repo in ("camenduru/dinov3-vitl16-pretrain-lvd1689m", "ZhengPeng7/BiRefNet"):
        snapshot_download(repo, max_workers=8)
    # The default background remover needs a gated account; BiRefNet is the open equivalent.
    for name in ("pipeline.json", "pipeline_mv.json"):
        p = Path(MODEL, name)
        cfg = json.loads(p.read_text())
        cfg["args"]["rembg_model"]["args"]["model_name"] = "ZhengPeng7/BiRefNet"
        cfg["args"]["image_cond_model"]["args"]["model_name"] = "camenduru/dinov3-vitl16-pretrain-lvd1689m"
        p.write_text(json.dumps(cfg))
    volume.commit()


@app.function(gpu="H100", cpu=8, memory=65536, timeout=1200)
def generate(kind: str, pictures: dict[str, bytes], seeds: str) -> dict[str, bytes]:
    import subprocess, time
    t = time.time()
    work, out = Path("/tmp/in"), Path(VOL, "out")
    work.mkdir(exist_ok=True); out.mkdir(exist_ok=True)
    for name, data in pictures.items():
        (work / name).write_bytes(data)
    subprocess.run(["/py310/bin/python", "/worker.py", kind, seeds, str(work), str(out), MODEL], check=True)
    volume.commit()
    print(f"[time] GPU machine used for {time.time() - t:.0f}s")
    files = [out / f"{kind}-{s}.glb" for s in seeds.split(",")] + list(work.glob("view_*.png"))
    return {p.name: p.read_bytes() for p in files}


def save(result):
    d = ROOT / "models/raw"; d.mkdir(parents=True, exist_ok=True)
    for name, data in result.items():
        (d / name).write_bytes(data)
        print("saved", name, f"{len(data) / 1e6:.1f} MB")


@app.local_entrypoint()
def fetch():
    download.remote()


@app.local_entrypoint()
def head(seeds: str = "42@20,42@32"):
    save(generate.remote("head", {"face.webp": (ROOT / "references/face.webp").read_bytes()}, seeds))


@app.local_entrypoint()
def bust(seeds: str = "42,7"):
    """Head from the face close-up plus the matching piece of the back view."""
    ref = ROOT / "references"      # face-back.png comes from tools/align_back.py
    pictures = {"front.webp": (ref / "face.webp").read_bytes(), "back.webp": (ref / "face-back.png").read_bytes()}
    save(generate.remote("bust", pictures, seeds))


@app.local_entrypoint()
def body(seeds: str = "42,7", views: str = "front,side,back"):
    save(generate.remote("body", {f"{v}.webp": (ROOT / f"references/{v}.webp").read_bytes() for v in views.split(",")}, seeds))
