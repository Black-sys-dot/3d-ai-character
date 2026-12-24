"""Saves pictures of the half-body mode: check_body.py OUT_PREFIX SHOTS.json [HEIGHT]"""
import os, sys
import base64, json, os, sys, shutil
from pathlib import Path
WEB = Path(__file__).resolve().parent.parent / "app/web"
os.environ.update(__EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/10_nvidia.json", __NV_PRIME_RENDER_OFFLOAD="1", __GLX_VENDOR_LIBRARY_NAME="nvidia")
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("WebKit", "6.0")
from gi.repository import GLib, Gtk, WebKit
out, shots, size = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "700"
NAME = f"check-{os.getpid()}.json"; shutil.copy(shots, WEB / NAME); Gtk.init(); loop = GLib.MainLoop(); win = Gtk.Window(default_width=60, default_height=60, title="companion check")
content = WebKit.UserContentManager(); content.register_script_message_handler("host", None)
def got(_m, v):
    m = json.loads(v.to_string())
    for i, u in enumerate(m.pop("sheet", [])): Path(f"{out}-{i}.png").write_bytes(base64.b64decode(u.split(",")[1]))
    print(*m.pop("report", []), sep="\n"); print({k: m[k] for k in m if k != "box"} or "saved"); loop.quit()
content.connect("script-message-received::host", got); view = WebKit.WebView(user_content_manager=content); view.get_settings().set_allow_file_access_from_file_urls(True)
PAGE = next((f"check-{k}.html" for k in ("moves", "jitter", "hands", "layers") if f"--{k}" in sys.argv), "check-body.html"); view.load_uri((WEB / PAGE).as_uri() + f"?shots={NAME}&size={size}"); GLib.timeout_add_seconds(40, loop.quit); loop.run()
(WEB / NAME).unlink()
