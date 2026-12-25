# 3D AI character

A 3D character who lives on your Linux desktop. She follows the mouse with her eyes and head, talks, and reacts when you pat, poke, grab or carry her.

![She waves hi, gets her head patted, flips upside down and swings back](docs/her.avif)

## What she does

- **Looks around:** her eyes and head follow the mouse while it moves.
- **Says hi**, folds her arms, sulks and gets annoyed.
- **Pat her head** by stroking it with the mouse. **Click her** to poke her.
- **Hold her for a second** and pull: her cheek, arm, braid or top gives way and swings back.
- **Drag her** to carry her. Drop her at the top edge of the screen and she hangs upside down.
- **Talks:** 42 recorded lines, with lips and face that follow the words. Now and then she says something by herself.
- **Right-click** for the menu: her moves, mute, and two sizes (head and shoulders, or down to her hips).

![She waves, sulks with folded arms, gets her head patted, and hangs upside down from the top of the screen](docs/her.webp)

## Run her

You need a Wayland desktop with layer-shell support (made and tested on KDE Plasma) and [Git LFS](https://git-lfs.com), because her model is a large file.

On Arch-based systems:

```bash
sudo pacman -S --needed git-lfs gtk4-layer-shell webkitgtk-6.0 python-gobject python-cairo gst-plugins-base gst-plugins-good imagemagick
git lfs install
git clone https://github.com/Black-sys-dot/3d-ai-character.git
cd 3d-ai-character
python3 app/companion.py
```

To start her from your app list, with her own icon:

```bash
python3 tools/install_app.py
```

Run it again if you move the folder. `--remove` takes her out of the list.

- Following the mouse across the whole screen works on KDE Plasma only.
- With an NVIDIA card she is drawn on it, otherwise on the default one.

## What is in here

| Folder | What |
|---|---|
| `app/` | The desktop window and the live character (three.js) |
| `voice/` | Her recorded lines and the times of the letters in them |
| `tools/` | Scripts that build her head, body, clothes and lip movement |
| `tools/test/` | Tests on a hidden desktop, with a real mouse and silent sound |
| `references/` | The pictures she is built from |
| `assets/` | Body shapes and fabric photographs she is made with |
| `models/raw/` | Rough generated shapes, used as a guide for depth |
| `tests/` | Movement tests: `node --test tests/motion.test.mjs` |
| `LESSONS.md` | What went wrong while building her, and what fixed it |

The heavy build scripts run on [Modal](https://modal.com) with your own account.

## Credits

- [three.js](https://threejs.org), MIT licence, see `app/web/vendor/LICENSE`
- Body shape and part of the skin: [MakeHuman community](https://github.com/makehumancommunity/mpfb2), CC0
- Fabric photographs: [Poly Haven](https://polyhaven.com), CC0
- Voice made with [ElevenLabs](https://elevenlabs.io)
