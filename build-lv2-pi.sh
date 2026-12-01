#!/usr/bin/env bash
#
# Build Aether as an LV2 bundle on a Raspberry Pi (aarch64) and install it.
#
#   JOBS=4 ./build-lv2-pi.sh                 # build + install to ~/.lv2
#   JOBS=4 PREFIX=/usr/local ./build-lv2-pi.sh   # system-wide install
#   JOBS=4 BUILD_GUI=OFF ./build-lv2-pi.sh   # MOD GUI only, no X11 GUI
#
# The bundle carries both interfaces: the native X11 GUI (aether_ui.so) and
# the MOD web GUI in aether.lv2/modgui, so the same build works in Ardour,
# Carla, mod-host/mod-ui and pi-Stomp.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

JOBS="${JOBS:-4}"
BUILD_DIR="${BUILD_DIR:-$ROOT/build}"
BUILD_TYPE="${BUILD_TYPE:-Release}"
BUILD_GUI="${BUILD_GUI:-ON}"
BUILD_MODGUI="${BUILD_MODGUI:-ON}"
PREFIX="${PREFIX:-}"

if [ -n "$PREFIX" ]; then
	LV2_DIR="$PREFIX/lib/lv2"
	SUDO="${SUDO:-sudo}"
else
	LV2_DIR="${LV2_DIR:-$HOME/.lv2}"
	SUDO=""
fi

echo "==> Aether: jobs=$JOBS type=$BUILD_TYPE gui=$BUILD_GUI modgui=$BUILD_MODGUI"
echo "==> install dir: $LV2_DIR"

# --- dependencies -----------------------------------------------------------
missing=""
for hdr in /usr/include/X11/Xlib.h /usr/include/GL/gl.h; do
	[ -e "$hdr" ] || missing="$missing $hdr"
done
if [ "$BUILD_GUI" = "ON" ] && [ -n "$missing" ]; then
	echo "Missing development headers:$missing" >&2
	echo "On Raspberry Pi OS / Debian trixie install them with:" >&2
	echo "    sudo apt install build-essential cmake libx11-dev libgl-dev libglx-dev" >&2
	exit 1
fi

# --- submodules -------------------------------------------------------------
if [ -e "$ROOT/.git" ]; then
	echo "==> updating submodules"
	git -C "$ROOT" submodule update --init --depth 1 \
		extern/lv2 extern/pugl extern/nanovg
fi

# --- build ------------------------------------------------------------------
cmake -S "$ROOT" -B "$BUILD_DIR" \
	-DCMAKE_BUILD_TYPE="$BUILD_TYPE" \
	-DBUILD_GUI="$BUILD_GUI" \
	-DBUILD_MODGUI="$BUILD_MODGUI" \
	"$@"

cmake --build "$BUILD_DIR" -j "$JOBS"

# --- install ----------------------------------------------------------------
$SUDO mkdir -p "$LV2_DIR"
$SUDO rm -rf "$LV2_DIR/aether.lv2"
$SUDO cp -r "$BUILD_DIR/aether.lv2" "$LV2_DIR/"

echo "==> installed $LV2_DIR/aether.lv2"
find "$LV2_DIR/aether.lv2" -maxdepth 2 -type f | sort | sed 's/^/    /'
echo
echo "MOD / pi-Stomp hosts pick the web GUI up from aether.lv2/modgui."
echo "Restart mod-host / mod-ui (or rescan plugins) to see it."
