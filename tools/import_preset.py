#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pull a preset saved in the MOD GUI on the pi-Stomp into this repository.

A preset saved from mod-ui lives only on that device: mod-ui writes it as an
LV2 preset bundle under ~/.lv2 and nothing else ever sees it. Importing it
here turns it into a factory preset, so the next build ships it to the
pi-Stomp and the Zynthian alike.

    python3 tools/import_preset.py --list
    python3 tools/import_preset.py --all
    python3 tools/import_preset.py --name "Big Hall"

Imported presets land in tools/presets_user.py, kept apart from the curated
ones in tools/presets.py. Then:

    python3 tools/gen_presets.py
    JOBS=4 ./build-lv2-pi.sh --all --zyn-enable --pistomp-reload
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

from gen_modgui import parse_ports, TTL_IN, PLUGIN_URI  # noqa: E402

USER_FILE = os.path.join(HERE, "presets_user.py")

HEADER = '''# -*- coding: utf-8 -*-
"""Presets imported from a device by tools/import_preset.py.

Kept apart from the curated ones in tools/presets.py, but generated into the
bundle exactly the same way. Safe to edit by hand.
"""

PRESETS = [
]
'''


def ssh(host, command):
    out = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                          host, command],
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit("ssh %s failed: %s" % (host, out.stderr.strip() or out.returncode))
    return out.stdout


def find_presets(host, lv2_dir):
    """Preset .ttl files under the user LV2 dir that apply to Aether."""
    listing = ssh(host, "grep -rl '%s' %s/*.lv2/*.ttl 2>/dev/null || true"
                  % (PLUGIN_URI, lv2_dir))
    found = []
    for path in listing.split():
        if path.endswith("manifest.ttl"):
            continue
        text = ssh(host, "cat '%s'" % path)
        if "pset:Preset" not in text or PLUGIN_URI not in text:
            continue
        found.append((path, text))
    return found


def parse_preset(text):
    label = None
    m = re.search(r'rdfs:label\s+"([^"]+)"', text)
    if m:
        label = m.group(1)
    values = {}
    # lilv writes [ lv2:symbol "x" ; pset:value N ] blocks, order varies.
    for block in re.findall(r"\[(.*?)\]", text, re.S):
        sym = re.search(r'lv2:symbol\s+"([^"]+)"', block)
        val = re.search(r"pset:value\s+([-\d.eE]+)", block)
        if sym and val:
            values[sym.group(1)] = float(val.group(1))
    return label, values


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "preset"


def load_existing():
    if not os.path.exists(USER_FILE):
        return []
    scope = {}
    exec(compile(open(USER_FILE).read(), USER_FILE, "exec"), scope)  # noqa: S102
    return list(scope.get("PRESETS", []))


def write_user_file(presets):
    body = [HEADER.split("PRESETS = [")[0] + "PRESETS = ["]
    for slug, label, overrides in presets:
        body.append('    ("%s", "%s", {' % (slug, label.replace('"', '\\"')))
        for sym in sorted(overrides):
            body.append('        "%s": %s,' % (sym, repr(overrides[sym])))
        body.append("    }),")
    body.append("]")
    with open(USER_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(body) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="pistomp@pistomp.local")
    ap.add_argument("--lv2-dir", default="~/.lv2",
                    help="user LV2 directory on the device (mod-ui's MOD_USER_PLUGINS_DIR)")
    ap.add_argument("--list", action="store_true", help="show what is there and stop")
    ap.add_argument("--all", action="store_true", help="import every Aether preset found")
    ap.add_argument("--name", help="import just the preset with this label")
    args = ap.parse_args()

    ports = parse_ports(TTL_IN)
    found = find_presets(args.host, args.lv2_dir)
    if not found:
        print("no Aether presets saved on %s under %s" % (args.host, args.lv2_dir))
        print("save one from the MOD GUI first (the gear on the pedal -> save)")
        return

    parsed = []
    for path, text in found:
        label, values = parse_preset(text)
        parsed.append((path, label or os.path.basename(path)[:-4], values))

    if args.list:
        for path, label, values in parsed:
            print("  %-28s %3d ports  %s" % (label, len(values), path))
        return

    if args.name:
        parsed = [p for p in parsed if p[1] == args.name]
        if not parsed:
            sys.exit("no preset labelled %r; --list to see them" % args.name)
    elif not args.all:
        sys.exit("pick --all or --name NAME (--list to see them)")

    existing = load_existing()
    by_slug = {slug: i for i, (slug, _, _) in enumerate(existing)}

    for path, label, values in parsed:
        # Keep only what differs from the plugin's defaults, as the curated
        # presets do, so the entry says what the preset is actually about.
        overrides = {}
        for sym, val in values.items():
            p = ports.get(sym)
            if p is None:
                print("  skipping unknown port %s" % sym)
                continue
            if abs(val - p["default"]) > 1e-9:
                overrides[sym] = round(val, 6)
        slug = slugify(label)
        entry = (slug, label, overrides)
        if slug in by_slug:
            existing[by_slug[slug]] = entry
            print("  updated %-24s %d changed ports" % (slug, len(overrides)))
        else:
            existing.append(entry)
            print("  imported %-23s %d changed ports" % (slug, len(overrides)))

    write_user_file(existing)
    print("wrote %s" % os.path.relpath(USER_FILE, ROOT))
    print("now: python3 tools/gen_presets.py")


if __name__ == "__main__":
    main()
