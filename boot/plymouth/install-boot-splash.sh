#!/bin/sh
# Installs the DOOM loading boot splash system-wide and makes it the Plymouth theme (run as root).
# Fedora rebuilds the initramfs through plymouth-set-default-theme -R; Debian/Ubuntu through update-initramfs.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
THEME=doom-loading
[ "$(id -u)" = 0 ] || { echo "run as root: sudo sh $0" >&2; exit 1; }
rm -rf "/usr/share/plymouth/themes/$THEME"
cp -r "$HERE/$THEME" /usr/share/plymouth/themes/
if command -v plymouth-set-default-theme >/dev/null 2>&1; then
    echo "  previous theme: $(plymouth-set-default-theme)"
    plymouth-set-default-theme -R "$THEME"                       # -R: dracut rebuilds the initramfs
else
    update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth \
        "/usr/share/plymouth/themes/$THEME/$THEME.plymouth" 200
    update-alternatives --set default.plymouth "/usr/share/plymouth/themes/$THEME/$THEME.plymouth"
    update-initramfs -u
fi
echo "  default Plymouth theme: $THEME"
