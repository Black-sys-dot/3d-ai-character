#!/bin/sh
# the test mouse, built into build/tmp/mouse
cd "$(dirname "$0")"; B=../../../build/tmp/fake; mkdir -p $B; wayland-scanner client-header fi.xml $B/fi.h && wayland-scanner private-code fi.xml $B/fi.c && gcc -O1 -I$B -o ../../../build/tmp/mouse mouse.c $B/fi.c -lwayland-client -lm
