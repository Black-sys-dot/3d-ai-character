// A real mouse for the hidden test desktop. Reads lines: "m X Y" move, "d" press, "u" release. Never works on the user's own desktop.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wayland-client.h>
#include "fi.h"
static struct org_kde_kwin_fake_input *f;
static void add(void *d, struct wl_registry *r, uint32_t n, const char *i, uint32_t v) { if (!strcmp(i, "org_kde_kwin_fake_input")) f = wl_registry_bind(r, n, &org_kde_kwin_fake_input_interface, v < 4 ? v : 4); }
static void gone(void *d, struct wl_registry *r, uint32_t n) {}
int main() {
  const char *w = getenv("WAYLAND_DISPLAY"); if (!w || strncmp(w, "test-", 5)) { fprintf(stderr, "only for the test desktop\n"); return 2; }
  struct wl_display *d = wl_display_connect(w); if (!d) return 3; struct wl_registry *r = wl_display_get_registry(d); static const struct wl_registry_listener l = { add, gone }; wl_registry_add_listener(r, &l, 0); wl_display_roundtrip(d);
  if (!f) { fprintf(stderr, "no fake input\n"); return 4; } org_kde_kwin_fake_input_authenticate(f, "test", "test"); wl_display_roundtrip(d); char b[99]; double x, y;
  while (fgets(b, 99, stdin)) { if (sscanf(b, "m %lf %lf", &x, &y) == 2) org_kde_kwin_fake_input_pointer_motion_absolute(f, wl_fixed_from_double(x), wl_fixed_from_double(y)); else if (*b == 'd' || *b == 'u') org_kde_kwin_fake_input_button(f, 272, *b == 'd'); wl_display_roundtrip(d); }
  return 0; }
