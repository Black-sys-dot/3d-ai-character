#!/bin/sh
# build.sh [skin] : everything from her body to the app's files. "skin" also rebuilds the skin (slow). pack.py alone is enough after a change to ribbons.py, ruffle.py or pack.py.
set -e; cd "$(dirname "$0")/../.."; T=build/tmp; mkdir -p $T; PY=.venv/bin/python;
[ "$1" = skin ] && OPENBLAS_NUM_THREADS=2 $PY tools/body/skin.py build/skin-body.pickle
$PY tools/body/rig_json.py $T/rig.json; node tools/body/drape_poses.mjs $T/rig.json $T/poses.json > /dev/null; $PY tools/body/top.py $T/poses.json drape $T/top.npz > /dev/null
$PY tools/body/drape.py $T/drape 5e-5; node tools/body/drape.mjs $T/drape build/top-draped.f32 90 5; $PY tools/body/sleeves.py build/top-draped.f32 .36; $PY tools/body/polish.py build/top-draped.f32 .05 .33; $PY tools/body/pack.py build/top-draped-polished.f32
$PY tools/body/materials.py      # skin, creases, weave and denim pictures, from the photographs in assets/materials
