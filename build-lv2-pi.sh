#!/usr/bin/env bash
#
# Build Aether as an LV2 bundle on the dev Raspberry Pi (aarch64), install it
# locally and optionally push it to the pi-Stomp and/or the Zynthian.
#
#   JOBS=4 ./build-lv2-pi.sh                        # build + install to ~/.lv2
#   JOBS=4 ./build-lv2-pi.sh --pistomp              # ... and copy to the pi-Stomp
#   JOBS=4 ./build-lv2-pi.sh --zynthian             # ... and copy to the Zynthian
#   JOBS=4 ./build-lv2-pi.sh --all --no-local       # both devices, nothing locally
#   JOBS=4 PREFIX=/usr/local ./build-lv2-pi.sh      # system-wide local install
#   JOBS=4 BUILD_GUI=OFF ./build-lv2-pi.sh          # MOD GUI only, no X11 GUI
#
# The bundle carries both interfaces: the native X11 GUI (aether_ui.so) and the
# MOD web GUI in aether.lv2/modgui, so one build covers Ardour/Carla on the dev
# Pi, mod-ui on the pi-Stomp and the Zynthian's own UI.
#
# All three targets get the full bundle, X11 GUI included. Set
# ZYNTHIAN_BUILD_GUI=OFF for a Zynthian copy without the native UI (DSP + MOD
# GUI only); it is then built separately, because that is a different
# aether.ttl rather than a subset of the same one.
#
# Deploy targets (override any of them in the environment):
#   PISTOMP_HOST   pistomp@pistomp.local      PISTOMP_LV2   /home/pistomp/.lv2
#   ZYNTHIAN_HOST  root@zynthian.local        ZYNTHIAN_LV2  /usr/lib/lv2
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

JOBS="${JOBS:-4}"
BUILD_DIR="${BUILD_DIR:-$ROOT/build}"
BUILD_TYPE="${BUILD_TYPE:-Release}"
BUILD_GUI="${BUILD_GUI:-ON}"
BUILD_MODGUI="${BUILD_MODGUI:-ON}"
PREFIX="${PREFIX:-}"

PISTOMP_HOST="${PISTOMP_HOST:-pistomp@pistomp.local}"
PISTOMP_LV2="${PISTOMP_LV2:-/home/pistomp/.lv2}"
ZYNTHIAN_HOST="${ZYNTHIAN_HOST:-root@zynthian.local}"
ZYNTHIAN_LV2="${ZYNTHIAN_LV2:-/usr/lib/lv2}"
ZYNTHIAN_BUILD_GUI="${ZYNTHIAN_BUILD_GUI:-$BUILD_GUI}"

do_local=1
do_pistomp=0
do_zynthian=0
cmake_args=()

while [ $# -gt 0 ]; do
	case "$1" in
		--pistomp)  do_pistomp=1 ;;
		--zynthian) do_zynthian=1 ;;
		--all)      do_pistomp=1; do_zynthian=1 ;;
		--no-local) do_local=0 ;;
		--help|-h)
			awk 'NR>1 && /^#/ { sub(/^# ?/, ""); print; next } NR>1 { exit }' \
				"${BASH_SOURCE[0]}"
			exit 0
			;;
		--) shift; cmake_args+=("$@"); break ;;
		*)  cmake_args+=("$1") ;;
	esac
	shift
done

if [ -n "$PREFIX" ]; then
	LV2_DIR="$PREFIX/lib/lv2"
	SUDO="${SUDO:-sudo}"
else
	LV2_DIR="${LV2_DIR:-$HOME/.lv2}"
	SUDO=""
fi

echo "==> Aether: jobs=$JOBS type=$BUILD_TYPE gui=$BUILD_GUI modgui=$BUILD_MODGUI"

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

if [ "$do_pistomp" = 1 ] || [ "$do_zynthian" = 1 ]; then
	command -v rsync >/dev/null || {
		echo "rsync is needed to deploy; sudo apt install rsync" >&2
		exit 1
	}
fi

# --- submodules -------------------------------------------------------------
if [ -e "$ROOT/.git" ]; then
	echo "==> updating submodules"
	git -C "$ROOT" submodule update --init --depth 1 \
		extern/lv2 extern/pugl extern/nanovg
fi

# --- build ------------------------------------------------------------------
build_bundle() {
	local dir="$1" gui="$2"

	echo "==> building in $dir (BUILD_GUI=$gui)" >&2
	cmake -S "$ROOT" -B "$dir" \
		-DCMAKE_BUILD_TYPE="$BUILD_TYPE" \
		-DBUILD_GUI="$gui" \
		-DBUILD_MODGUI="$BUILD_MODGUI" \
		${cmake_args[@]+"${cmake_args[@]}"} >&2

	cmake --build "$dir" -j "$JOBS" >&2

	[ -d "$dir/aether.lv2" ] || { echo "no bundle at $dir/aether.lv2" >&2; exit 1; }
	printf '%s' "$dir/aether.lv2"
}

BUNDLE="$(build_bundle "$BUILD_DIR" "$BUILD_GUI")"

# The Zynthian wants a bundle with no native UI declared; that is a different
# aether.ttl, so it needs its own build directory rather than a second pass
# over this one.
ZYNTHIAN_BUNDLE="$BUNDLE"
if [ "$do_zynthian" = 1 ] && [ "$ZYNTHIAN_BUILD_GUI" != "$BUILD_GUI" ]; then
	ZYNTHIAN_BUNDLE="$(build_bundle "${BUILD_DIR}-zynthian" "$ZYNTHIAN_BUILD_GUI")"
fi

# --- local install ----------------------------------------------------------
if [ "$do_local" = 1 ]; then
	$SUDO mkdir -p "$LV2_DIR"
	$SUDO rm -rf "${LV2_DIR:?}/aether.lv2"
	$SUDO cp -r "$BUNDLE" "$LV2_DIR/"
	echo "==> installed $LV2_DIR/aether.lv2"
	find "$LV2_DIR/aether.lv2" -maxdepth 2 -type f | sort | sed 's/^/    /'
fi

# --- deploy -----------------------------------------------------------------
deploy() {
	local label="$1" host="$2" dir="$3" hint="$4" bundle="$5"

	echo "==> deploying to $label ($host:$dir)"
	if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$host" true 2>/dev/null; then
		echo "    cannot reach $host over ssh (key auth)." >&2
		echo "    check it is powered up and that your key is installed:" >&2
		echo "        ssh-copy-id $host" >&2
		return 1
	fi

	ssh "$host" "mkdir -p '$dir'"
	# No trailing slash on the source: rsync creates/refreshes $dir/aether.lv2,
	# and --delete only prunes stale files inside that bundle.
	rsync -a --delete ${RSYNC_OPTS:-} "$bundle" "$host:$dir/"
	echo "    copied to $host:$dir/aether.lv2"
	echo "    $hint"
}

rc=0
if [ "$do_pistomp" = 1 ]; then
	deploy "pi-Stomp" "$PISTOMP_HOST" "$PISTOMP_LV2" \
		"restart mod-ui (or reboot) so it rescans and picks up the MOD GUI." \
		"$BUNDLE" || rc=1
fi
if [ "$do_zynthian" = 1 ]; then
	deploy "Zynthian" "$ZYNTHIAN_HOST" "$ZYNTHIAN_LV2" \
		"regenerate the plugin list in the Zynthian UI (or reboot)." \
		"$ZYNTHIAN_BUNDLE" || rc=1
fi

if [ "$do_pistomp" = 0 ] && [ "$do_zynthian" = 0 ]; then
	echo
	echo "Nothing deployed. Add --pistomp, --zynthian or --all to copy the bundle"
	echo "to those devices from here."
fi

exit $rc
