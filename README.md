# 3D AI character

A 3D character who sits on your Linux desktop. She follows the mouse with her eyes and head, blinks, and reacts when you poke or carry her.

![Her, turned, from the front and from behind](docs/her.webp)

## Run her

You need a Wayland desktop with layer-shell support (made and tested on KDE Plasma) and [Git LFS](https://git-lfs.com), because her model is a large file.

On Arch-based systems:

```bash
sudo pacman -S --needed git-lfs gtk4-layer-shell webkitgtk-6.0 python-gobject python-cairo
git lfs install
git clone https://github.com/Black-sys-dot/3d-ai-character.git
cd 3d-ai-character
python3 app/companion.py
```

- Click her to poke her, hold and move to carry her.
- Following the mouse across the whole screen works on KDE Plasma only.
- With an NVIDIA card she is drawn on it, otherwise on the default one.

## What is in here

| Folder | What |
|---|---|
| `app/` | The desktop window and her live model (three.js) |
| `tools/` | Scripts that build her from the pictures, and check her for holes and jumps |
| `references/` | The pictures she is built from |
| `models/raw/` | Rough generated shapes, used as a guide for depth |
| `tests/` | Movement tests: `node --test tests/motion.test.mjs` |
| `LESSONS.md` | What went wrong while building her, and what fixed it |

The build scripts run on [Modal](https://modal.com) with your own account.

three.js is included under its MIT licence, see `app/web/vendor/LICENSE`.
