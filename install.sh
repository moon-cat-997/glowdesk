#!/usr/bin/env bash
# Install a standalone desktop copy without requiring a permanent source checkout.
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  --local) local_only=1 ;;
  "") local_only=0 ;;
  *) echo 'Usage: ./install.sh [--local]' >&2; exit 2 ;;
esac

check_deps() {
  command -v cc >/dev/null && command -v pkexec >/dev/null && command -v setfacl >/dev/null &&
  test -f /usr/include/libusb-1.0/libusb.h &&
  /usr/bin/python3 -c 'import gi,gi._gi_cairo,cairo,sys; gi.require_version("Gtk","4.0"); from gi.repository import Gtk; sys.exit(int(sys.version_info < (3,11) or Gtk.get_minor_version()<10))'
}
if ! check_deps 2>/dev/null; then
  if ((local_only)); then echo "Missing dependencies. See README.md." >&2; exit 1; fi
  if command -v pacman >/dev/null; then
    sudo pacman -S --needed python python-gobject python-cairo gtk4 acl polkit gcc libusb
  elif command -v apt-get >/dev/null; then
    sudo apt-get install python3 python3-gi python3-gi-cairo gir1.2-gtk-4.0 acl pkexec gcc libc6-dev libusb-1.0-0-dev
  elif command -v dnf >/dev/null; then
    sudo dnf install python3 python3-gobject python3-cairo gtk4 acl polkit gcc libusb1-devel
  fi
  check_deps || { echo 'Requires Python 3.11+, GTK 4.10+, PyGObject, Cairo, polkit, acl, cc and libusb headers.' >&2; exit 1; }
fi
base="${XDG_DATA_HOME:-$HOME/.local/share}/glowdesk"
mkdir -p "$base"
stage=$(mktemp -d "$base/stage.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/glowdesk" "$stage/assets"
cp glowdesk/*.py glowdesk/style.css "$stage/glowdesk/"
cp assets/{glowdesk-v2.fw,glowdesk-v3.fw,SHA256SUMS} "$stage/assets/"
cp run.sh install-launcher.sh glowdesk.svg README.md LICENSE "$stage/"
# Keep the README's user guide and example available after the download is removed.
mkdir -p "$stage/docs/media" "$stage/examples"
cp docs/{guide,build,effects-research}.md "$stage/docs/"
cp docs/media/effect-studio.gif "$stage/docs/media/"
cp examples/neon-tide.json "$stage/examples/"
cp 70-glowdesk.rules "$stage/"
chmod +x "$stage/run.sh" "$stage/install-launcher.sh"
cp vendor/wb32/LICENSE "$stage/LICENSE-WB32"
cc -O2 -Ivendor/wb32 -I/usr/include/libusb-1.0 vendor/wb32/*.c -lusb-1.0 -o "$stage/assets/wb32"
(cd "$stage" && /usr/bin/python3 -c 'from glowdesk.update import checked_image; checked_image()')
"$stage/assets/wb32" -V
mkdir -p "$base/app"
cp -R "$stage/." "$base/app/"
"$base/app/install-launcher.sh"
if ((!local_only)) && [[ -t 0 ]]; then
  echo 'Allow the active desktop user to access the two lighting interfaces on reconnect?'
  if read -r -p 'Install the system USB rule with sudo [Y/n] ' choice && [[ "$choice" =~ ^([Yy]|[Yy][Ee][Ss])?$ ]]; then
    sudo install -m644 70-glowdesk.rules /etc/udev/rules.d/70-glowdesk.rules
    sudo udevadm control --reload-rules
    echo 'Reconnect the keyboard and mouse once to use the access rule.'
  fi
fi
echo "Installed in $base/app. Open Glowdesk from Applications."
