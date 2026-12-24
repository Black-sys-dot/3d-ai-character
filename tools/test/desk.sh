# desk.sh half|head OUT.png : the real app on a hidden virtual desktop, its sound into a sink nobody hears; stops everything it started
B=build/tmp; cd "$(dirname "$0")/../.."; mkdir -p $B; S=her-test-$1; M=$(pactl load-module module-null-sink sink_name=$S sink_properties=device.description=$S)
SAFE="PULSE_SINK=$S GST_PLUGIN_FEATURE_RANK=pulsesink:MAX,pipewiresink:NONE"
KWIN_WAYLAND_NO_PERMISSION_CHECKS=1 setsid dbus-run-session -- kwin_wayland --virtual --width 1920 --height 1080 --socket test-$1 --no-lockscreen "env $SAFE GDK_BACKEND=wayland WAYLAND_DISPLAY=test-$1 python3 -u ${3:-app/companion.py --$1 --selftest $2}" > $B/desk-$1.log 2>&1 &
G=$!; for i in $(seq 1 ${WAIT:-28}); do sleep 1; grep -q '^{' $B/desk-$1.log && break; done; kill -TERM -- -$G 2>/dev/null; sleep 1; kill -KILL -- -$G 2>/dev/null; [ -n "$M" ] && pactl unload-module $M
grep -E '^\{|Traceback|Error' $B/desk-$1.log | cut -c1-${CUT:-600}
