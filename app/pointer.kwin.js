// Runs inside KWin while she is open: tells her where the mouse is, 100 times a second at most. Position only.
let last = 0;
workspace.cursorPosChanged.connect(() => {
    const now = Date.now();
    if (now - last < 10) return;
    last = now;
    const p = workspace.cursorPos;
    callDBus("local.desktopcompanion", "/", "local.desktopcompanion", "Pointer", Math.round(p.x) + "," + Math.round(p.y));
});
