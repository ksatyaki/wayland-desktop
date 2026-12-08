# DOOM loading screen (Plymouth)

The loading indicator of the modern DOOM games as a Plymouth boot splash: a point-down pentagram traced one stroke
at a time inside a broken, slowly turning ring of fire. Each new stroke is a yellow-hot streak that runs from one point
of the star to the next and cools to orange; once the star is complete it holds, burns out and is traced again (a
4.8 s loop). Black
screen, the loader in the bottom-right corner, "LOADING" to its left in Cormorant; "SHUTTING DOWN" and "RESTARTING"
on the way down.

| File | What it is |
|---|---|
| `doom-loading/` | The installable theme: `doom-loading.plymouth`, the generated `doom-loading.script`, 75 loader frames, the three labels, the passphrase field |
| `doom-loading.script.in` | The Plymouth script, by hand: layout, frame flipping, passphrase/question prompts, fsck messages |
| `install-boot-splash.sh` | Copies the theme to `/usr/share/plymouth/themes/`, sets it as default, rebuilds the initramfs (root) |
| `test-splash.sh` | Shows it for a few seconds without touching the initramfs; run from a text console |
| `../../tools/doom-loading-plymouth.py` | Draws every PNG and writes the `.script`/`.plymouth` files |

## Rebuilding the images

```sh
tools/doom-loading-plymouth.py boot/plymouth/doom-loading --preview /tmp/doom-loading.webp
```

Needs Python with Pillow and numpy. `--preview` also writes `-frames.png` (four moments of the loop),
`-corner.webp` (the README animation) and the full-screen animation. `--font` swaps the label font
(default `~/.fonts/cormorant/Cormorant-Medium.otf`; the games use a flared sans closer to Optima, e.g. Marcellus).

The frames are pre-rendered because the script plugin can only move, scale, rotate and fade whole images: the glow
is a heat field (thin strokes, the streak and the ring blurred at several radii and summed), mapped through a
deep red -> orange -> yellow ramp sampled from screenshots. The images are drawn for a 1600 px tall screen and the
script scales them once at start-up. The ring is one 72° pattern repeated five times and turns 72° per loop, so
the loop has no seam.

## Notes

- Plymouth shows only with `rhgb` (Fedora) or `splash` (Debian/Ubuntu) on the kernel command line.
- On this NVIDIA laptop the driver is left out of the initramfs (`/usr/lib/dracut/dracut.conf.d/99-nvidia.conf`),
  so the splash starts on the firmware framebuffer (simpledrm) and moves over when `nvidia-drm` loads. Expect a
  short blink at that point.
- No disk encryption here, so the passphrase prompt (a thin ember frame in the middle of the screen) is untested
  on real hardware.
- Back to Fedora's default: `sudo plymouth-set-default-theme -R bgrt`.
