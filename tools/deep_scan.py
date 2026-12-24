"""Looks for faults on its own: see-through holes in her, and sudden jumps while she moves. Draws off-screen.
    python3 tools/deep_scan.py MODEL.glb OUT_FOLDER holes|turn|nod|tilt|blink|braid          one job per run, about 20 s; jobs may run two at a time
holes: 24 views; every hole is boxed in OUT/holes.png (gaps between the front locks, neck and braid are natural; look for boxes on skin or in the middle of hair). The others move her in small even steps; a step that changes the picture much more than its neighbours is a jump, boxed in OUT/JOB.png."""
import json, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

model, out, job = sys.argv[1], Path(sys.argv[2]), sys.argv[3]; out.mkdir(parents=True, exist_ok=True); HERE = Path(__file__).parent
line = lambda a, b, n: [round(a + (b - a) * i / (n - 1), 4) for i in range(n)]
JOBS = {
    "holes": [{"view": v} for v in range(0, 360, 30)] + [{"headYaw": y, "headPitch": p, "headRoll": r} for y in (-.5, .5) for p, r in ((-.2, 0), (.2, 0), (0, .14), (0, -.14))] + [{"headPitch": -.2}, {"headPitch": .2}, {"lids": 0}, {"smile": 1}],
    "turn": [{"headYaw": y} for y in line(-.45, .45, 31)], "nod": [{"headPitch": y} for y in line(-.2, .2, 25)], "tilt": [{"headRoll": y} for y in line(-.15, .15, 21)],
    "blink": [{"lids": y} for y in line(.85, 0, 31)], "braid": [{"view": 150, "headYaw": y} for y in line(-.45, .45, 25)],
}
size = 900 if job == "holes" else 600; pre = out / f"{job}-raw"; poses = JOBS[job]
subprocess.run([sys.executable, str(HERE / "check_live.py"), model, str(pre), str(size), "", json.dumps(poses)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=58)
files = [Path(f"{pre}-{i}.png") for i in range(len(poses))]; missing = [f for f in files if not f.exists()]
if missing: sys.exit(f"{job}: {len(missing)} pictures missing, scan not valid")
pics = [Image.open(f).convert("RGBA") for f in files]; back = lambda p: Image.alpha_composite(Image.new("RGBA", p.size, (59, 66, 82, 255)), p).convert("RGB")


def spots(mask, least):
    """Connected patches in a true/false picture: (area, box), biggest first."""
    left = set(map(tuple, np.argwhere(mask).tolist())); found = []
    while left:
        todo = [left.pop()]; hit = []
        while todo:
            y, x = todo.pop(); hit.append((y, x))
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if q in left: left.remove(q); todo.append(q)
        if len(hit) >= least: ys, xs = zip(*hit); found.append((len(hit), (min(xs), min(ys), max(xs), max(ys))))
    return sorted(found, reverse=True)


def sheet(cells, cols, name):
    w, h = cells[0].size; s = Image.new("RGB", (cols * w, -(-len(cells) // cols) * h), "white")
    for i, c in enumerate(cells): s.paste(c, (i % cols * w, i // cols * h))
    s.save(out / name)


if job == "holes":
    cells = []
    for pose, p in zip(poses, pics):
        a = np.asarray(p)[..., 3]; pad = Image.fromarray(np.pad((a < 60).astype(np.uint8) * 255, 1, constant_values=255)); pad = pad.copy(); ImageDraw.floodfill(pad, (0, 0), 7); inside = (np.asarray(pad) == 255)[1:-1, 1:-1]; got = spots(inside, 25)[:6]
        pic = back(p); d = ImageDraw.Draw(pic); d.text((8, 8), json.dumps(pose), fill="white")
        for n, b in got: d.rectangle((b[0] - 6, b[1] - 6, b[2] + 6, b[3] + 6), outline=(80, 255, 120), width=2)
        cells.append(pic.resize((450, 450), Image.LANCZOS)); print(json.dumps(pose), "holes:", [(n, b) for n, b in got] or "none")
    sheet(cells, 6, "holes.png")
else:
    small = [np.asarray(back(p).resize((300, 300), Image.BOX), np.float32).mean(-1) for p in pics]; step = np.stack([np.abs(b - a) for a, b in zip(small, small[1:])]); cells = []; flagged = 0
    for i in range(len(step)):
        near = np.max([step[j] for j in range(max(0, i - 2), min(len(step), i + 3)) if j != i], 0); wide = np.asarray(Image.fromarray(near).resize((60, 60), Image.BOX).resize((300, 300), Image.BILINEAR)); jump = step[i] - 1.8 * np.maximum(near, wide) > 16; got = spots(jump, 5)[:4]
        if got:
            flagged += 1; print(job, json.dumps(poses[i]), "->", json.dumps(poses[i + 1]), "jump at", [(n, b) for n, b in got]); x0, y0, x1, y1 = got[0][1]; cx, cy = (x0 + x1), (y0 + y1); box = (max(0, cx - 90), max(0, cy - 90), max(0, cx - 90) + 180, max(0, cy - 90) + 180); cells += [back(pics[i]).crop(box).resize((360, 360)), back(pics[i + 1]).crop(box).resize((360, 360))]
    print(job, "steps:", len(step), "with a jump:", flagged, "| mean change per step: %.2f to %.2f" % (step.mean((1, 2)).min(), step.mean((1, 2)).max()))
    if cells: sheet(cells[:16], 4, f"{job}.png")
for f in files: f.unlink()
