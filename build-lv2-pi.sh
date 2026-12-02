#!/usr/bin/env bash
#
# Build Aether as an LV2 bundle on the dev Raspberry Pi (aarch64), install it
# locally and optionally push it to the pi-Stomp and/or the Zynthian.
#
#   JOBS=4 ./build-lv2-pi.sh                        # build + install to ~/.lv2
#   JOBS=4 ./build-lv2-pi.sh --pistomp              # ... and copy to the pi-Stomp
#   JOBS=4 ./build-lv2-pi.sh --zynthian             # ... and copy to the Zynthian
#   JOBS=4 ./build-lv2-pi.sh --all --no-local       # both devices, nothing locally
#   JOBS=4 ./build-lv2-pi.sh --zynthian --zyn-enable # ... and register it there
#   JOBS=4 ./build-lv2-pi.sh --pistomp --pistomp-reload  # ... and restart mod-ui
#   JOBS=4 PREFIX=/usr/local ./build-lv2-pi.sh      # system-wide local install
#   JOBS=4 BUILD_GUI=OFF ./build-lv2-pi.sh          # MOD GUI only, no X11 GUI
#   JOBS=4 GUI_GL31=OFF ./build-lv2-pi.sh           # stock OpenGL 3.3 GUI build
#
# The bundle carries both interfaces: the native X11 GUI (aether_ui.so) and the
# MOD web GUI in aether.lv2/modgui, so one build covers Ardour/Carla on the dev
# Pi, mod-ui on the pi-Stomp and the Zynthian's own UI.
#
# --zyn-enable registers the plugin with the Zynthian after copying it. Copying
# the bundle is not enough on its own:
#   * zynthian keeps an engines DB (engine_config.json). A plugin missing from
#     it does not exist as far as the UI is concerned, so it cannot be added to
#     a chain and never becomes a JACK client.
#   * a newly scanned plugin is added to that DB DISABLED, so it still does not
#     show up in the engine list until it is enabled.
#   * that DB also records whether the plugin has a native UI, by grepping its
#     TTL for X11UI. zynthian only launches jalv.gtk3 -- the jalv that can show
#     the X11 GUI on the VNC display -- for plugins recorded as having one, so
#     a bundle whose UI was added later stays headless until the DB is rebuilt.
# zynengine_tool.py -r ENABLE does all of it and the UI reloads the file by
# itself, so nothing is restarted.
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
# The Pi's V3D driver stops at OpenGL 3.1 / GLSL 1.40, so the stock GUI build
# (GLSL 1.50 via NanoVG's GL3 backend, 3.30 in the plugin's own shaders) never
# opens a window -- on the dev Pi and on the Zynthian's VNC display alike. On
# by default here because this script only ever targets Raspberry Pis.
GUI_GL31="${GUI_GL31:-ON}"
# Upstream passes -msse3 on x86 but nothing at all on aarch64, so the DSP is
# built for the generic armv8-a baseline rather than this Pi's core. Dropped
# automatically if the compiler rejects it; set CPU_TUNE= to skip.
CPU_TUNE="${CPU_TUNE--mcpu=native}"
PREFIX="${PREFIX:-}"

PISTOMP_HOST="${PISTOMP_HOST:-pistomp@pistomp.local}"
PISTOMP_LV2="${PISTOMP_LV2:-/home/pistomp/.lv2}"
ZYNTHIAN_HOST="${ZYNTHIAN_HOST:-root@zynthian.local}"
ZYNTHIAN_LV2="${ZYNTHIAN_LV2:-/usr/lib/lv2}"
ZYNTHIAN_BUILD_GUI="${ZYNTHIAN_BUILD_GUI:-$BUILD_GUI}"
PLUGIN_URI="${PLUGIN_URI:-http://github.com/Dougal-s/Aether}"
# mod-ui caches plugin info, presets included, so a bundle that gains presets
# keeps showing the old list until the service is restarted.
PISTOMP_RELOAD_CMD="${PISTOMP_RELOAD_CMD:-sudo systemctl restart mod-ui}"
ZYN_TOOL="${ZYN_TOOL:-/zynthian/zynthian-sys/sbin/zynengine_tool.py}"

do_local=1
do_pistomp=0
do_zynthian=0
do_zyn_rescan=0
do_pistomp_reload=0
cmake_args=()

while [ $# -gt 0 ]; do
	case "$1" in
		--pistomp)  do_pistomp=1 ;;
		--zynthian) do_zynthian=1 ;;
		--all)      do_pistomp=1; do_zynthian=1 ;;
		--no-local) do_local=0 ;;
		--zyn-enable|--zyn-rescan) do_zyn_rescan=1 ;;
		--pistomp-reload) do_pistomp_reload=1 ;;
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

echo "==> Aether: jobs=$JOBS type=$BUILD_TYPE gui=$BUILD_GUI modgui=$BUILD_MODGUI gl31=$GUI_GL31"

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

if [ -n "$CPU_TUNE" ]; then
	if echo 'int main(){return 0;}' | \
		${CXX:-c++} $CPU_TUNE -x c++ - -o /dev/null >/dev/null 2>&1; then
		# -mcpu= sets the instruction set as well as the scheduling, so show
		# what "native" actually resolved to rather than leaving it implicit.
		resolved="$(${CXX:-c++} $CPU_TUNE -Q --help=target 2>/dev/null \
			| awk '/^[[:space:]]+-m(cpu|arch)=/ && NF > 1 { printf "%s%s ", $1, $2 }')"
		echo "==> CPU tuning: $CPU_TUNE  ${resolved:-(resolved target unavailable)}"
	else
		echo "==> compiler rejected '$CPU_TUNE'; building without CPU tuning" >&2
		CPU_TUNE=""
	fi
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
		-DGUI_GL31="$GUI_GL31" \
		-DCMAKE_C_FLAGS="$CPU_TUNE" \
		-DCMAKE_CXX_FLAGS="$CPU_TUNE" \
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
	echo
	echo "Soundshed Guitar adds plugins by file, not by scanning: in its Plugin"
	echo "Host, pick $LV2_DIR/aether.lv2/manifest.ttl"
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
	ps_hint="mod-ui caches plugin info: re-run with --pistomp-reload, or on the"
	ps_hint="$ps_hint device: $PISTOMP_RELOAD_CMD"
	[ "$do_pistomp_reload" = 1 ] && ps_hint="restarting mod-ui..."

	if deploy "pi-Stomp" "$PISTOMP_HOST" "$PISTOMP_LV2" "$ps_hint" "$BUNDLE"; then
		if [ "$do_pistomp_reload" = 1 ]; then
			ssh "$PISTOMP_HOST" "$PISTOMP_RELOAD_CMD" \
				|| { echo "    restarting mod-ui failed; check the service name with" >&2
				     echo "    ssh $PISTOMP_HOST 'systemctl list-units --type=service | grep -i mod'" >&2
				     rc=1; }
		fi
	else
		rc=1
	fi
fi
if [ "$do_zynthian" = 1 ]; then
	zyn_hint="not registered yet: re-run with --zyn-enable, or on the device:"
	zyn_hint="$zyn_hint $ZYN_TOOL -r ENABLE $PLUGIN_URI"
	[ "$do_zyn_rescan" = 1 ] && zyn_hint="registering it with zynthian..."

	if deploy "Zynthian" "$ZYNTHIAN_HOST" "$ZYNTHIAN_LV2" "$zyn_hint" \
		"$ZYNTHIAN_BUNDLE"
	then
		if [ "$do_zyn_rescan" = 1 ]; then
			# Login shell: the tool needs ZYNTHIAN_SYS_DIR from the profile.
			# -r regenerates the engines DB when the plugin is not in it yet,
			# ENABLE then flips the flag a fresh scan leaves off.
			ssh "$ZYNTHIAN_HOST" \
				"bash -lc '$ZYN_TOOL -r ENABLE $PLUGIN_URI'" \
				|| { echo "    registering with zynthian failed" >&2; rc=1; }
			echo "    list all engines: ssh $ZYNTHIAN_HOST \"bash -lc '$ZYN_TOOL INFO'\""
		fi
	else
		rc=1
	fi
fi

if [ "$do_pistomp" = 0 ] && [ "$do_zynthian" = 0 ]; then
	echo
	echo "Nothing deployed. Add --pistomp, --zynthian or --all to copy the bundle"
	echo "to those devices from here."
fi

exit $rc
