#!/bin/sh
# Shows the DOOM loading splash for a few seconds without rebooting, then puts the previous theme back.
# Run it from a text console (Ctrl+Alt+F3, log in there), not from inside the desktop: plymouthd needs the
# display the compositor otherwise holds. Ctrl+Alt+F1/F2 takes you back afterwards.
#   sh boot/plymouth/test-splash.sh [SECONDS] [boot|shutdown|reboot]
set -e
if [ -n "$WAYLAND_DISPLAY$DISPLAY" ]; then
    echo "Run this from a text console (Ctrl+Alt+F3), not from inside the desktop: the compositor holds the" >&2
    echo "screen, and with DISPLAY set plymouthd skips udev and finds no GPU." >&2
    exit 1
fi
HERE=$(cd "$(dirname "$0")" && pwd)
SECS=${1:-10}
MODE=${2:-boot}
prev=$(plymouth-set-default-theme)
sudo rm -rf /usr/share/plymouth/themes/doom-loading
sudo cp -r "$HERE/doom-loading" /usr/share/plymouth/themes/
sudo plymouth-set-default-theme doom-loading                    # no -R: the initramfs is left alone
trap 'sudo plymouth quit 2>/dev/null; sudo plymouth-set-default-theme "$prev"; sudo chmod 644 /tmp/plymouth-test.log' EXIT
case "$MODE" in boot) DMODE=boot;; *) DMODE=shutdown;; esac
sudo env -u DISPLAY -u WAYLAND_DISPLAY plymouthd --mode="$DMODE" --debug --debug-file=/tmp/plymouth-test.log
[ "$MODE" = reboot ] && sudo plymouth change-mode --reboot
sudo plymouth show-splash
sleep "$SECS"
echo "previous theme restored: $prev. plymouthd's log: /tmp/plymouth-test.log (look for 'script' errors)"
