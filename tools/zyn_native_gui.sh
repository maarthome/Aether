#!/usr/bin/env bash
#
# Turn Aether's native X11 GUI on or off on the Zynthian, per plugin.
#
#   ./tools/zyn_native_gui.sh status
#   ./tools/zyn_native_gui.sh off
#   ./tools/zyn_native_gui.sh on
#
# Zynthian decides whether to launch jalv.gtk3 (which can show the X11 GUI on
# the VNC display) or plain headless jalv from one field: the engine's "UI"
# entry in /zynthian/config/engine_config.json, which it fills by looking for
# "X11UI" in the plugin's TTL when it scans. Clearing that field makes it run
# Aether headless while every other plugin keeps its GUI -- unlike switching
# the VNC server off, which takes the GUI away from all of them.
#
# The GUI is the expensive part: rendering the window and then re-encoding
# every frame for VNC costs far more than the reverb itself.
#
# Takes effect the next time the engine starts, so reload the processor (or
# the chain) afterwards; a running Aether keeps the mode it was started with.
set -euo pipefail

HOST="${ZYNTHIAN_HOST:-root@zynthian.local}"
CONFIG="${ZYNTHIAN_ENGINE_CONFIG:-/zynthian/config/engine_config.json}"
PLUGIN_URI="${PLUGIN_URI:-http://github.com/Dougal-s/Aether}"
ACTION="${1:-status}"

case "$ACTION" in
	on|off|status) ;;
	*) echo "usage: $0 [status|on|off]" >&2; exit 2 ;;
esac

remote_python() {
	ssh -o BatchMode=yes -o ConnectTimeout=10 "$HOST" "python3 - '$CONFIG' '$PLUGIN_URI' '$ACTION'" <<'PYEOF'
import json, sys

path, uri, action = sys.argv[1], sys.argv[2], sys.argv[3]

try:
    with open(path) as f:
        engines = json.load(f)
except FileNotFoundError:
    sys.exit("no engine config at %s; has the plugin been scanned yet?" % path)

matches = [k for k, v in engines.items()
           if isinstance(v, dict) and v.get("URL") == uri]
if not matches:
    sys.exit("no engine with URL %s in %s" % (uri, path))

for key in matches:
    entry = engines[key]
    current = entry.get("UI") or ""
    if action == "status":
        print("%s: native GUI %s (UI=%r)"
              % (key, "on" if current else "off", current))
        continue

    wanted = "X11UI" if action == "on" else ""
    if current == wanted:
        print("%s: already %s" % (key, action))
        continue
    entry["UI"] = wanted
    print("%s: native GUI %s -> %s" % (key, "on" if current else "off", action))

if action != "status":
    with open(path, "w") as f:
        json.dump(engines, f, indent=4)
    print("wrote %s" % path)
PYEOF
}

remote_python

if [ "$ACTION" != "status" ]; then
	echo
	echo "Reload the Aether processor on the Zynthian for this to take effect"
	echo "(chain options -> Reload), or restart the chain."
fi
