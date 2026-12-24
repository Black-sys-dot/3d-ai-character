#!/usr/bin/env python3
"""Puts her into the app list of the desktop (for this user only), or takes her out again:  install_app.py [--remove]"""
import subprocess, sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
SHARE = Path.home() / ".local/share"
ENTRY = SHARE / "applications/desktop-companion.desktop"
ICONS = {n: SHARE / f"icons/hicolor/{n}x{n}/apps/desktop-companion.png" for n in (48, 64, 128, 256, 512)}

if "--remove" in sys.argv:
    for file in (ENTRY, *ICONS.values()):
        file.unlink(missing_ok=True)
else:
    for n, file in ICONS.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["magick", str(APP / "icon.png"), "-resize", f"{n}x{n}", str(file)], check=True)
    run = f'/usr/bin/python3 "{APP / "companion.py"}"'
    ENTRY.write_text(f"""[Desktop Entry]
Type=Application
Name=Desktop Companion
GenericName=3D character
Comment=She sits beside you on your desktop and reacts
Exec={run}
Icon=desktop-companion
Terminal=false
StartupNotify=false
Categories=Utility;
Keywords=companion;character;her;anime;3D;
Actions=half;head;

[Desktop Action half]
Name=Down to her hips
Exec={run} --half

[Desktop Action head]
Name=Only head and shoulders
Exec={run} --head
""")
subprocess.run("kbuildsycoca6 --noincremental >/dev/null 2>&1 || update-desktop-database ~/.local/share/applications 2>/dev/null || true", shell=True)      # the menu notices at once
print("removed" if "--remove" in sys.argv else f"installed: {ENTRY}")
