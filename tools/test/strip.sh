# strip.sh shots.json out size tile : film strips
B=build/tmp; cd "$(dirname "$0")/../.."; mkdir -p $B; find $B -name "$2-[0-9]*.png" -delete; python3 tools/check_body.py $B/$2 build/tmp/$(basename $1) ${3:-420} --moves 2>&1 | grep -v -iE "warning|^$" | cut -c1-6000; ls $B/$2-0.png >/dev/null && magick montage $(ls -v $B/$2-*.png) -background '#59606e' -tile ${4:-8x} -geometry +2+2 $B/$2.png
