"""Runs inside the Modal machine under Python 3.10, which Pixal3D's prebuilt parts need.

  worker.py head|bust|body SEED,SEED IN_DIR OUT_DIR MODEL_DIR
"""
import json
import math
import os
import sys
import time
from pathlib import Path

os.chdir("/pixal")
sys.path.insert(0, "/pixal")


def frame_views(rembg, work, fill=.895, size=1700, shared=False):
    """Cuts her out of each picture and centres her the way the cameras expect."""
    import numpy as np
    from PIL import Image
    d = 3.1192049980163574
    # She faces the camera in view 0; the side picture is taken from her right.
    poses = {"front": [[1, 0, 0, 0], [0, 0, -1, -d], [0, 1, 0, 0], [0, 0, 0, 1]],
             "side": [[0, 0, -1, -d], [-1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]],
             "back": [[-1, 0, 0, 0], [0, 0, 1, d], [0, 1, 0, 0], [0, 0, 0, 1]]}
    frames, first = [], None
    for name, pose in poses.items():
        src = work / f"{name}.webp"
        if not src.exists():
            continue
        cut = rembg(Image.open(src).convert("RGB")).convert("RGBA")
        a = np.array(cut)[..., 3] > 100
        ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
        rect = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
        if shared:      # pictures already line up: cut them all like the front one (mirrored for the back)
            first = first or rect
            rect = first if name == "front" else (cut.width - first[2], first[1], cut.width - first[0], first[3])
        box = cut.crop(tuple(int(v) for v in rect))
        k = fill * size / box.height
        box = box.resize((round(box.width * k), round(box.height * k)), Image.Resampling.LANCZOS)
        view = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        view.paste(box, ((size - box.width) // 2, (size - box.height) // 2))
        view.save(work / f"view_{name}.png")
        frames.append({"file_path": f"view_{name}.png", "name": name, "transform_matrix": pose})
    (work / "transforms.json").write_text(json.dumps({"camera_angle_x": 0.3490658503988659, "mesh_scale": 1.0, "frames": frames}))


kind, seeds, work, out, model = sys.argv[1], sys.argv[2].split(","), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
t = time.time()
if kind == "head":
    import inference as run
    pipe = run.init_pipeline(model)
    args = dict(image_path=str(work / "face.webp"))
else:
    import inference_mv as run
    pipe = run.init_pipeline(model)
    frame_views(run.make_rembg(pipe), work, shared=kind == "bust")
    args = dict(views_dir=str(work))
print(f"[time] models ready {time.time() - t:.0f}s", flush=True)
run.init_pipeline = lambda *a, **k: pipe      # load once, reuse for every seed
for seed in seeds:                            # "42" or "42@30": seed, then camera angle in degrees
    number, _, fov = seed.partition("@")
    if kind == "head":
        args["manual_fov"] = math.radians(float(fov or 20))
    run.run_inference(output_path=str(out / f"{kind}-{seed}.glb"), seed=int(number), resolution=1536, **args)
    print(f"[time] seed {seed} done {time.time() - t:.0f}s", flush=True)
