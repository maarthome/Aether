#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate the Aether MOD GUI (icon template, stylesheet, modgui.ttl) and the
screenshot/thumbnail artwork from one layout table plus the plugin's own TTL.

    python3 tools/gen_modgui.py

Everything it writes is committed to the repository, so running this is only
needed after editing tools/layout.py or the port list in resources/aether.ttl.in.
"""
import json
import math
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import layout as L  # noqa: E402

TTL_IN = os.path.join(ROOT, "resources", "aether.ttl.in")
OUTDIR = os.path.join(ROOT, "resources", "modgui")
PLUGIN_URI = "http://github.com/Dougal-s/Aether"

# Audio ports, in the order mod-ui should stack the jacks. Checked against the
# plugin TTL at generation time.
AUDIO_IN = [("in_left", "In Left"), ("in_right", "In Right")]
AUDIO_OUT = [("out_left", "Out Left"), ("out_right", "Out Right")]


# --------------------------------------------------------------- ttl ports --
def parse_ports(path):
    """Pull index/symbol/name/range/properties out of the plugin TTL."""
    text = open(path, encoding="utf-8").read()
    blocks, i = [], 0
    while i < len(text):
        if text[i] == "[":
            depth, j = 1, i + 1
            while j < len(text) and depth:
                depth += (text[j] == "[") - (text[j] == "]")
                j += 1
            inner = text[i + 1:j - 1]
            if "lv2:index" in inner and "lv2:symbol" in inner:
                blocks.append(inner)
                i = j
                continue
        i += 1

    ports, audio = [], []
    for b in blocks:
        flat, nested, k = "", [], 0
        while k < len(b):
            if b[k] == "[":
                depth, m = 1, k + 1
                while m < len(b) and depth:
                    depth += (b[m] == "[") - (b[m] == "]")
                    m += 1
                nested.append(b[k + 1:m - 1])
                k = m
                continue
            flat += b[k]
            k += 1

        def g(pat, cast=str, src=None):
            mo = re.search(pat, src if src is not None else flat)
            return cast(mo.group(1)) if mo else None

        if "lv2:AudioPort" in flat:
            audio.append(g(r'lv2:symbol "([^"]+)"'))
            continue
        if "lv2:ControlPort" not in flat:
            continue
        ports.append(dict(
            index=g(r"lv2:index (\d+)", int),
            symbol=g(r'lv2:symbol "([^"]+)"'),
            name=g(r'lv2:name "([^"]+)"'),
            default=g(r"lv2:default ([-\d.e]+)", float),
            minimum=g(r"lv2:minimum ([-\d.e]+)", float),
            maximum=g(r"lv2:maximum ([-\d.e]+)", float),
            unit=g(r"units:unit units:(\w+)"),
            props=[p.strip() for p in re.findall(r"lv2:portProperty ([^;\n]+)", flat)],
            # mod-ui swaps the formatted number for a scale point's label when
            # the two match; Aether uses that to show "Off" at the bottom of
            # the modulation and drive ranges.
            zero_label=next((lab for lab, val in
                             re.findall(r'rdfs:label "([^"]+)";\s*rdf:value ([-\d.]+)', b)
                             if float(val) == 0.0), None),
        ))
    missing = [s for s, _ in AUDIO_IN + AUDIO_OUT if s not in audio]
    if missing:
        sys.exit("audio ports not found in the plugin TTL: " + ", ".join(missing))
    return {p["symbol"]: p for p in ports}


def short_name(name):
    """MOD shows shortName on small screens; 16 chars is the documented cap."""
    if len(name) <= 16:
        return name
    words = name.split()
    out = " ".join(w[:4] for w in words)
    return out[:16].strip()


# ------------------------------------------------------------------ html --
def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def cover_square(w, h):
    """Side of a square whose inscribed circle still covers a w*h rectangle.

    The drag element is rotated by mod-ui, so it has to stay over its control
    at every angle; the wrapper clips the overhang.
    """
    return int(math.ceil(math.hypot(w, h))) + 4


def hit_div(sym, w, h, cls):
    n = cover_square(w, h)
    half = n // 2
    return (
        '<div class="{cls}" mod-role="input-control-port" mod-port-symbol="{s}" '
        'mod-widget="film" mod-widget-rotation="360" '
        'style="width:{n}px;height:{n}px;margin-left:-{h2}px;margin-top:-{h2}px"></div>'
    ).format(cls=cls, s=sym, n=n, h2=half)


def build_html(ports):
    o = []
    a = o.append
    a('<div class="aether {{{cns}}}">')

    # ---- header -----------------------------------------------------------
    a('  <div class="ae-head" mod-role="drag-handle">')
    a('    <span class="ae-brand">AETHER</span>')
    a('    <span class="ae-model">ALGORITHMIC REVERB</span>')
    a('  </div>')


    for i, m in enumerate(L.METERS):
        a('  <div class="ae-meter" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
          '<div class="ae-meter-fill ae-meter-{k}"></div></div>'.format(k="in" if i == 0 else "out", **m))
    a('  <span class="ae-meter-label ae-meter-label-in">IN</span>')
    a('  <span class="ae-meter-label ae-meter-label-out">OUT</span>')

    b = L.BYPASS
    a('  <div class="ae-bypass" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px" '
      'mod-role="bypass"><div class="ae-bypass-led" mod-role="bypass-light"></div>'
      '<span>ON</span></div>'.format(**b))

    a('  <span class="ae-seeds-label">SEEDS</span>')

    # Audio jacks. mod-ui looks each one up as
    # [mod-role=<dir>-audio-port][mod-port-symbol=<symbol>] and silently skips
    # the connector when nothing matches, so the plugin would show no audio
    # in/out on the pedalboard at all.
    a('  <div class="mod-pedal-input">')
    for sym, name in AUDIO_IN:
        a('    <div class="mod-audio-input" mod-role="input-audio-port" '
          'mod-port-symbol="{s}" title="{n}"></div>'.format(s=sym, n=name))
    a('  </div>')
    a('  <div class="mod-pedal-output">')
    for sym, name in AUDIO_OUT:
        a('    <div class="mod-audio-output" mod-role="output-audio-port" '
          'mod-port-symbol="{s}" title="{n}"></div>'.format(s=sym, n=name))
    a('  </div>')

    # ---- panels -----------------------------------------------------------
    for p in L.PANELS:
        if p.get("kind") in ("header", "seeds"):
            continue
        a('  <div class="ae-panel" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
          '<span class="ae-panel-title">{t}</span></div>'.format(t=esc(p["title"]), **p))
    for p in L.SUBPANELS:
        a('  <div class="ae-sub" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
          '<span class="ae-sub-title">{t}</span></div>'.format(t=esc(p["title"]), **p))
    for g in L.FILTER_GRAPHS:
        curves = [c["filters"] for c in g["curves"]]
        a('  <div class="ae-graph" data-graph="{k}" data-curves=\'{f}\' '
          'data-fmin="{fmin}" data-fmax="{fmax}" data-dbmax="{dbmax}" '
          'data-dbmin="{dbmin}" data-w="{w}" data-h="{h}" '
          'style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
          .format(k=g["key"], x=g["x"], y=g["y"], w=g["w"], h=g["h"],
                  f=json.dumps(curves).replace("'", "&#39;"),
                  fmin=L.GRAPH_FMIN, fmax=L.GRAPH_FMAX,
                  dbmax=L.GRAPH_DBMAX, dbmin=L.GRAPH_DBMIN))
        a('    <svg viewBox="0 0 {w} {h}">'.format(w=g["w"], h=g["h"]))
        a('      ' + graph_axes_svg(g))
        for ci, c in enumerate(g["curves"]):
            a('      <path class="ae-response ae-response-{c}" data-curve="{i}"></path>'
              .format(c=c["color"], i=ci))
        a('    </svg>')
        # Draggable handles: sideways sets the cutoff, up/down the shelf gain,
        # the same gesture the native GUI uses. mod-ui has no widget for a
        # control that moves two ports at once, so aether.js drives these and
        # pushes values back with funcs.set_port_value().
        for c in g["curves"]:
            for kind, en_sym, cut_sym, gain_sym in c["filters"]:
                cut = ports[cut_sym]
                attrs = [
                    'class="ae-handle ae-handle-{}"'.format(c["color"]),
                    'data-enable="{}"'.format(en_sym),
                    'data-cut="{}"'.format(cut_sym),
                    'data-cut-min="{}"'.format(cut["minimum"]),
                    'data-cut-max="{}"'.format(cut["maximum"]),
                    'data-cut-default="{}"'.format(cut["default"]),
                    'title="{}"'.format(esc(cut["name"])),
                ]
                if gain_sym:
                    gp = ports[gain_sym]
                    attrs += [
                        'data-gain="{}"'.format(gain_sym),
                        'data-gain-min="{}"'.format(gp["minimum"]),
                        'data-gain-max="{}"'.format(gp["maximum"]),
                        'data-gain-default="{}"'.format(gp["default"]),
                    ]
                a('    <div ' + " ".join(attrs) + '></div>')
        a('  </div>')
        for ci, c in enumerate(g["curves"]):
            if c["label"]:
                a('  <span class="ae-legend ae-legend-{c}" style="left:{x}px;top:{y}px">'
                  '{t}</span>'.format(c=c["color"], x=g["x"] + 8 + ci * 62,
                                      y=g["y"] + 6, t=esc(c["label"])))
    for v in L.VLABELS:
        a('  <span class="ae-vlabel" style="left:{x}px;top:{y}px">{t}</span>'
          .format(t=esc(v["text"]), x=v["x"], y=v["y"]))

    # ---- controls ---------------------------------------------------------
    for c in L.CONTROLS:
        sym = c["sym"]
        port = ports[sym]
        kind = c["kind"]
        data = ' data-min="{mn}" data-max="{mx}" data-log="{lg}"'.format(
            mn=port["minimum"], mx=port["maximum"],
            lg=1 if any("logarithmic" in p for p in port["props"]) else 0)

        if kind == "knob":
            s = c["size"]
            x, y = c["cx"] - s // 2, c["cy"] - s // 2
            a('  <div class="ae-knob" data-symbol="{s}"{d} style="left:{x}px;top:{y}px;'
              'width:{sz}px;height:{sz}px">'.format(s=sym, d=data, x=x, y=y, sz=s))
            a('    <div class="ae-knob-arc"></div>')
            a('    <div class="ae-knob-dial" mod-role="input-control-port" mod-port-symbol="{s}" '
              'mod-widget="film" mod-widget-rotation="270"></div>'.format(s=sym))
            a('    <span class="ae-knob-label">{t}</span>'.format(t=esc(c["label"])))
            a('    <span class="ae-knob-value" mod-role="input-control-value" '
              'mod-port-symbol="{s}"></span>'.format(s=sym))
            a('  </div>')

        elif kind == "fader":
            a('  <div class="ae-fader" data-symbol="{s}"{d} style="left:{x}px;top:{y}px;'
              'width:{w}px;height:{h}px">'.format(s=sym, d=data, **c))
            a('    <span class="ae-fader-label">{t}</span>'.format(t=esc(c["label"])))
            a('    <div class="ae-fader-track">')
            a('      <div class="ae-fader-fill"></div>')
            a('      ' + hit_div(sym, c["w"], c["h"], "ae-fader-hit"))
            a('    </div>')
            a('    <span class="ae-fader-value" mod-role="input-control-value" '
              'mod-port-symbol="{s}"></span>'.format(s=sym))
            a('  </div>')

        elif kind == "toggle":
            a('  <div class="ae-toggle" data-symbol="{s}" mod-role="input-control-port" '
              'mod-port-symbol="{s}" mod-widget="switch" style="left:{x}px;top:{y}px;'
              'width:{w}px;height:{h}px"><span>{t}</span></div>'
              .format(s=sym, t=esc(c["label"]), x=c["x"], y=c["y"], w=c["w"], h=c["h"]))

        elif kind == "number":
            extra = " ae-num-seed" if c.get("cls") == "seed" else ""
            a('  <div class="ae-num{e}" data-symbol="{s}"{d} style="left:{x}px;'
              'top:{y}px;width:{w}px;height:{h}px">'
              .format(e=extra, s=sym, d=data, x=c["x"], y=c["y"],
                      w=c["w"], h=c["h"]))
            a('    <span class="ae-num-label">{t}</span>'.format(t=esc(c["label"])))
            # The drag area covers the whole box: a thin strip over the label
            # was impossible to find.
            a('    <div class="ae-num-box">')
            a('      ' + hit_div(sym, c["w"], c["h"], "ae-num-hit"))
            a('      <span class="ae-num-value" mod-role="input-control-value" '
              'mod-port-symbol="{s}"></span>'.format(s=sym))
            a('    </div>')
            a('  </div>')

        elif kind == "select":
            a('  <div class="ae-select" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
              .format(**c))
            a('    <span class="ae-select-label">{t}</span>'.format(t=esc(c["label"])))
            a('    <select mod-role="input-control-port" mod-port-symbol="{s}" '
              'mod-widget="select">'.format(s=sym))
            for val, lab in c["options"]:
                a('      <option value="{v}">{l}</option>'.format(v=val, l=esc(lab)))
            a('    </select>')
            a('  </div>')
        else:
            raise ValueError("unknown control kind: " + kind)

    a('</div>')
    return "\n".join(o) + "\n"




# --- filter response, mirroring the shader in src/UI/aether_ui.cpp --------
CUTOFF_MAX = 22000.0


def _lp6(f, cutoff):
    c = 2.0 * cutoff - 1.0
    a = c / (c + 1.0)
    tmp = (a - 1.0) * (math.pi * f)
    return 1.0 / math.sqrt(1.0 + tmp * tmp)


def _lowshelf(f, cutoff, gain):
    if cutoff >= 1.0:
        return gain
    sqrt2 = math.sqrt(2.0)
    w = math.pi * f
    K = math.tan(math.pi * cutoff / 2.0)
    a0 = 1 + sqrt2 * K + K * K
    a1 = (-2 + 2 * K * K) / a0
    a2 = (1 - sqrt2 * K + K * K) / a0
    sqrt2G = math.sqrt(2 * gain)
    b0 = (1 + sqrt2G * K + gain * K * K) / a0
    b1 = (-2 + 2 * gain * K * K) / a0
    b2 = (1 - sqrt2G * K + gain * K * K) / a0
    cosw, sinw = math.cos(w), math.sin(w)
    sw2 = sinw * sinw
    num = (b0 * (cosw * cosw - sw2) + b1 * cosw + b2) ** 2 + sw2 * (2 * b0 * cosw + b1) ** 2
    den = (2 * cosw * cosw - 1 + a1 * cosw + a2) ** 2 + sw2 * (2 * cosw + a1) ** 2
    return math.sqrt(num / den)


def response_db(freq, filters, values):
    # Combined magnitude in dB at freq Hz, as the GUI shader computes it.
    f = freq / CUTOFF_MAX
    g = 1.0
    for kind, en_sym, cut_sym, gain_sym in filters:
        if values.get(en_sym, 0.0) < 0.5:
            continue
        w = values.get(cut_sym, 0.0) / CUTOFF_MAX
        if kind == "lp6":
            g *= _lp6(f, w)
        elif kind == "hp6":
            g *= _lp6(w, f)
        elif kind == "lowshelf":
            g *= _lowshelf(f, w, 10.0 ** (values.get(gain_sym, 0.0) / 20.0))
        elif kind == "highshelf":
            g *= _lowshelf(w, f, 10.0 ** (values.get(gain_sym, 0.0) / 20.0))
    return 20.0 * math.log10(max(g, 1e-7))


def graph_x(freq, w):
    return w * math.log(freq / L.GRAPH_FMIN) / math.log(L.GRAPH_FMAX / L.GRAPH_FMIN)


def graph_y(db, h):
    t = (L.GRAPH_DBMAX - db) / (L.GRAPH_DBMAX - L.GRAPH_DBMIN)
    return h * min(1.0, max(0.0, t))


def response_path(g, filters, values, n=120):
    pts = []
    for i in range(n + 1):
        t = i / n
        freq = L.GRAPH_FMIN * (L.GRAPH_FMAX / L.GRAPH_FMIN) ** t
        pts.append((graph_x(freq, g["w"]),
                    graph_y(response_db(freq, filters, values), g["h"])))
    return "M" + " L".join("{:.1f},{:.1f}".format(x, y) for x, y in pts)


def graph_axes_svg(g):
    # Grid, ticks and labels: frequency on x (log), dB on y.
    o = []
    w, h = g["w"], g["h"]
    ticks = L.GRAPH_FTICKS_WIDE if g.get("ticks") == "wide" else L.GRAPH_FTICKS
    for freq, label in ticks:
        x = graph_x(freq, w)
        o.append('<line class="ae-grid" x1="%.1f" y1="0" x2="%.1f" y2="%d"/>' % (x, x, h))
        o.append('<text class="ae-axis-x" x="%.1f" y="%d">%s</text>' % (x, h - 3, label))
    for db in L.GRAPH_DBTICKS:
        y = graph_y(db, h)
        cls = "ae-grid ae-grid-zero" if db == 0 else "ae-grid"
        o.append('<line class="%s" x1="0" y1="%.1f" x2="%d" y2="%.1f"/>' % (cls, y, w, y))
        if db in (0, -24):
            lab = ("+%d" % db) if db > 0 else str(db)
            o.append('<text class="ae-axis-y" x="2" y="%.1f">%s</text>' % (y - 2, lab))
    o.append('<text class="ae-axis-unit ae-axis-unit-x" x="%d" y="9">dB</text>' % (w - 3))
    o.append('<text class="ae-axis-unit ae-axis-unit-x" x="%d" y="%d">Hz</text>' % (w - 3, h - 3))
    return "".join(o)


def filter_path(w, h):
    pts = []
    for i in range(61):
        t = i / 60
        lo = 1 / (1 + math.exp(-(t - 0.18) * 16))
        hi = 1 / (1 + math.exp((t - 0.82) * 16))
        v = lo * hi
        pts.append((t * w, h - 0.12 * h - v * h * 0.72))
    return "M" + " L".join("{:.1f},{:.1f}".format(x, y) for x, y in pts)


# ------------------------------------------------------------------- css --
CSS_HEAD = """/* Aether MOD GUI -- generated by tools/gen_modgui.py, do not edit by hand. */

.aether.{{{cns}}} {
    position: relative;
    width: %(W)dpx;
    height: %(H)dpx;
    background: linear-gradient(180deg, %(bg2)s 0%%, %(bg)s 100%%);
    border: 1px solid %(edge)s;
    border-radius: 6px;
    box-sizing: border-box;
    font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
    color: %(text)s;
    /* Not hidden: the audio jacks sit outside the body, as MOD expects. The
       rotating drag areas are clipped by their own wrappers, not by this. */
    overflow: visible;
    -webkit-user-select: none;
    user-select: none;
}
.aether.{{{cns}}} * { box-sizing: border-box; }

.aether.{{{cns}}} .ae-head {
    position: absolute; left: 0; top: 0; width: 100%%; height: 34px;
    background: linear-gradient(180deg, #252a33 0%%, #1c2028 100%%);
    border-bottom: 1px solid %(edge)s;
    cursor: move;
}
.aether.{{{cns}}} .ae-brand {
    position: absolute; left: 16px; top: 8px;
    font-size: 15px; font-weight: 700; letter-spacing: 3px; color: %(text)s;
}
.aether.{{{cns}}} .ae-model {
    position: absolute; left: 110px; top: 12px;
    font-size: 9px; letter-spacing: 2px; color: %(dim)s;
}

.aether.{{{cns}}} .ae-screen {
    position: absolute; background: %(screen)s;
    border: 1px solid %(edge)s; border-radius: 3px; overflow: hidden;
}
.aether.{{{cns}}} .ae-screen-grid {
    position: absolute; inset: 0;
    background-image:
        linear-gradient(to right, rgba(255,255,255,.035) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(255,255,255,.035) 1px, transparent 1px);
    background-size: 60px 25px;
}
.aether.{{{cns}}} .ae-screen-curve { position: absolute; inset: 0; width: 100%%; height: 100%%; }
.aether.{{{cns}}} .ae-curve-in  { fill: rgba(92,143,184,.22); stroke: %(accent)s;  stroke-width: 1; }
.aether.{{{cns}}} .ae-curve-out { fill: rgba(184,97,107,.20); stroke: %(accent2)s; stroke-width: 1; }

.aether.{{{cns}}} .ae-meter {
    position: absolute; background: #0a0c10;
    border: 1px solid %(edge)s; border-radius: 2px; overflow: hidden;
}
.aether.{{{cns}}} .ae-meter-fill {
    position: absolute; left: 0; right: 0; bottom: 0; height: 42%%;
    background: linear-gradient(180deg, %(meter)s 0%%, #2d5c99 100%%);
}
.aether.{{{cns}}} .ae-meter-out { height: 36%%; }
.aether.{{{cns}}} .ae-meter-label {
    position: absolute; font-size: 9px; letter-spacing: 1px; color: %(dim)s;
}
.aether.{{{cns}}} .ae-meter-label-in  { left: %(mlx)dpx; top: %(mly)dpx; color: %(accent)s; }
.aether.{{{cns}}} .ae-meter-label-out { left: %(mlx)dpx; top: %(mly2)dpx; color: %(accent2)s; }

.aether.{{{cns}}} .ae-bypass {
    position: absolute; border: 1px solid %(knob_edge)s; border-radius: 4px;
    background: linear-gradient(180deg, %(panel2)s, %(panel)s);
    cursor: pointer; text-align: center;
}
.aether.{{{cns}}} .ae-bypass span {
    position: absolute; left: 0; right: 0; bottom: 4px;
    font-size: 8px; letter-spacing: 1px; color: %(dim)s;
}
.aether.{{{cns}}} .ae-bypass-led {
    position: absolute; left: 50%%; top: 8px; width: 10px; height: 10px;
    margin-left: -5px; border-radius: 50%%; background: #3a424f;
}
.aether.{{{cns}}} .ae-bypass-led.on {
    background: #67d08a; box-shadow: 0 0 7px rgba(103,208,138,.85);
}

.aether.{{{cns}}} .ae-seeds-label {
    position: absolute; left: 24px; top: 171px;
    font-size: 10px; letter-spacing: 2px; color: %(label)s;
}

.aether.{{{cns}}} .ae-panel {
    position: absolute; background: %(panel)s;
    border: 1px solid %(edge)s; border-radius: 4px;
}
.aether.{{{cns}}} .ae-panel-title {
    position: absolute; left: 0; right: 0; top: 7px; text-align: center;
    font-size: 10px; letter-spacing: 2px; color: %(label)s;
}
.aether.{{{cns}}} .ae-sub {
    position: absolute; background: %(panel2)s;
    border: 1px solid %(edge)s; border-radius: 4px;
}
.aether.{{{cns}}} .ae-sub-title {
    position: absolute; left: 0; right: 0; top: 5px; text-align: center;
    font-size: 9px; letter-spacing: 2px; color: %(dim)s;
}
.aether.{{{cns}}} .ae-graph {
    position: absolute; background: %(screen)s;
    border: 1px solid %(edge)s; border-radius: 3px;
}
.aether.{{{cns}}} .ae-graph svg { width: 100%%; height: 100%%; display: block; }
.aether.{{{cns}}} .ae-response {
    fill: none; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round;
}
.aether.{{{cns}}} .ae-response-accent  { stroke: %(accent)s; }
.aether.{{{cns}}} .ae-response-accent2 { stroke: %(accent2)s; }
.aether.{{{cns}}} .ae-legend {
    position: absolute; font-size: 9px; letter-spacing: 1px;
}
.aether.{{{cns}}} .ae-legend-accent  { color: %(accent)s; }
.aether.{{{cns}}} .ae-legend-accent2 { color: %(accent2)s; }
.aether.{{{cns}}} .ae-handle {
    position: absolute; width: 11px; height: 11px; margin: -6px 0 0 -6px;
    border-radius: 50%%; border: 2px solid %(screen)s;
    cursor: grab; opacity: 0; pointer-events: none;
    transition: opacity .12s linear;
}
.aether.{{{cns}}} .ae-handle.on { opacity: 1; pointer-events: auto; }
.aether.{{{cns}}} .ae-handle.dragging { cursor: grabbing; }
.aether.{{{cns}}} .ae-handle-accent  { background: %(accent)s; }
.aether.{{{cns}}} .ae-handle-accent2 { background: %(accent2)s; }
.aether.{{{cns}}} .ae-grid { stroke: rgba(255,255,255,.10); stroke-width: 1; }
.aether.{{{cns}}} .ae-grid-zero { stroke: rgba(255,255,255,.22); }
.aether.{{{cns}}} .ae-axis-x,
.aether.{{{cns}}} .ae-axis-y,
.aether.{{{cns}}} .ae-axis-unit {
    fill: %(dim)s; font-family: Helvetica, Arial, sans-serif; font-size: 8px;
}
.aether.{{{cns}}} .ae-axis-x { text-anchor: middle; }
.aether.{{{cns}}} .ae-axis-unit { font-size: 7px; opacity: .75; }
.aether.{{{cns}}} .ae-axis-unit-x { text-anchor: end; }
.aether.{{{cns}}} .ae-vlabel {
    position: absolute; font-size: 9px; letter-spacing: 2px; color: %(dim)s;
    transform: rotate(-90deg); transform-origin: left top; white-space: nowrap;
}

/* ---- knob ---- */
.aether.{{{cns}}} .ae-knob { position: absolute; }
.aether.{{{cns}}} .ae-knob-arc {
    position: absolute; inset: -4px; border-radius: 50%%;
    background: conic-gradient(from 225deg,
        %(accent)s calc(var(--ae-frac, 0) * 270deg), rgba(255,255,255,.07) 0deg);
    -webkit-mask: radial-gradient(circle, transparent 0 62%%, #000 63%%, #000 72%%, transparent 73%%);
    mask: radial-gradient(circle, transparent 0 62%%, #000 63%%, #000 72%%, transparent 73%%);
    pointer-events: none;
}
.aether.{{{cns}}} .ae-knob-dial {
    position: absolute; inset: 0; border-radius: 50%%;
    background:
        radial-gradient(circle at 50%% 34%%, #3a414d 0%%, %(knob_face)s 58%%, #22272f 100%%);
    border: 1px solid %(knob_edge)s;
    box-shadow: 0 2px 4px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.06);
    cursor: ns-resize;
}
.aether.{{{cns}}} .ae-knob-dial::after {
    content: ""; position: absolute; left: 50%%; top: 13%%;
    width: 2px; height: 26%%; margin-left: -1px; border-radius: 1px;
    background: %(pointer)s;
}
.aether.{{{cns}}} .ae-knob-label {
    position: absolute; left: 50%%; top: 100%%; margin-top: 4px;
    transform: translateX(-50%%); white-space: nowrap;
    font-size: 9px; letter-spacing: 1px; color: %(label)s;
}
.aether.{{{cns}}} .ae-knob-value {
    position: absolute; left: 50%%; top: 100%%; margin-top: 15px;
    transform: translateX(-50%%); white-space: nowrap;
    font-size: 9px; color: %(dim)s; cursor: text;
}

/* ---- fader ---- */
.aether.{{{cns}}} .ae-fader { position: absolute; }
.aether.{{{cns}}} .ae-fader-track {
    position: absolute; inset: 0; overflow: hidden;
    background: #0d1014; border: 1px solid %(edge)s; border-radius: 3px;
    cursor: ns-resize;
}
.aether.{{{cns}}} .ae-fader-fill {
    position: absolute; left: 0; right: 0; bottom: 0; height: 50%%;
    background: linear-gradient(180deg, %(meter)s 0%%, #27508a 100%%);
}
.aether.{{{cns}}} .ae-fader-hit { position: absolute; left: 50%%; top: 50%%; background: transparent; }
.aether.{{{cns}}} .ae-fader-label {
    position: absolute; left: 50%%; bottom: 100%%; margin-bottom: 5px;
    transform: translateX(-50%%); white-space: nowrap;
    font-size: 9px; letter-spacing: 1px; color: %(label)s;
}
.aether.{{{cns}}} .ae-fader-value {
    position: absolute; left: 50%%; top: 100%%; margin-top: 5px;
    transform: translateX(-50%%); white-space: nowrap;
    font-size: 9px; color: %(dim)s; cursor: text;
}

/* ---- toggle ---- */
.aether.{{{cns}}} .ae-toggle {
    position: absolute; border: 1px solid %(knob_edge)s; border-radius: 3px;
    background: linear-gradient(180deg, %(panel2)s, #1d222a);
    cursor: pointer; text-align: center;
}
.aether.{{{cns}}} .ae-toggle span {
    position: absolute; left: 0; right: 0; top: 50%%; transform: translateY(-50%%);
    font-size: 9px; letter-spacing: 1px; color: %(dim)s;
}
.aether.{{{cns}}} .ae-toggle.on {
    background: linear-gradient(180deg, #37506a, #2a3d52);
    border-color: %(accent)s;
}
.aether.{{{cns}}} .ae-toggle.on span { color: #dce6f2; }

/* ---- number ---- */
.aether.{{{cns}}} .ae-num { position: absolute; }
.aether.{{{cns}}} .ae-num-box {
    position: absolute; inset: 0; overflow: hidden;
    background: #0d1014; border: 1px solid %(edge)s; border-radius: 3px;
    cursor: ns-resize;
}
.aether.{{{cns}}} .ae-num-hit { position: absolute; left: 50%%; top: 50%%; background: transparent; }
.aether.{{{cns}}} .ae-num-label {
    position: absolute; left: 0; right: 0; bottom: 100%%; margin-bottom: 2px;
    text-align: center; font-size: 8px; letter-spacing: 1px;
    color: %(label)s; pointer-events: none;
}
.aether.{{{cns}}} .ae-num-value {
    position: absolute; left: 0; right: 0; top: 50%%; transform: translateY(-50%%);
    text-align: center; font-size: 10px; color: %(text)s; pointer-events: none;
}
/* Seeds: drag the box up or down to re-roll. Bright so they read at a
   glance, since they are the one value you cannot infer from the sound. */
.aether.{{{cns}}} .ae-num-seed .ae-num-box { border-color: #5a4f1e; }
.aether.{{{cns}}} .ae-num-seed .ae-num-value {
    color: %(seed)s; font-weight: 700; font-size: 11px;
}
.aether.{{{cns}}} .ae-num-seed .ae-num-label { color: #b9a94e; }

/* ---- audio jacks ----
   mod-ui's own stylesheet draws the connectors; these rules only place the two
   stacks against the left and right edges of the panel. */
.aether.{{{cns}}} .mod-pedal-input {
    position: absolute; left: -88px; top: 60px; width: 88px;
}
.aether.{{{cns}}} .mod-pedal-output {
    position: absolute; right: -87px; top: 60px; width: 87px;
}
.aether.{{{cns}}} .mod-pedal-input .mod-audio-input,
.aether.{{{cns}}} .mod-pedal-output .mod-audio-output {
    position: relative; margin-bottom: 13px;
}

/* ---- select ---- */
.aether.{{{cns}}} .ae-select { position: absolute; }
.aether.{{{cns}}} .ae-select-label {
    position: absolute; left: 0; bottom: 100%%; margin-bottom: 3px;
    font-size: 8px; letter-spacing: 1px; color: %(label)s;
}
.aether.{{{cns}}} .ae-select select {
    width: 100%%; height: 100%%; background: #0d1014; color: %(text)s;
    border: 1px solid %(knob_edge)s; border-radius: 3px;
    font-size: 10px; letter-spacing: 1px; padding: 0 4px;
}
"""


def build_css():
    vals = dict(L.COL)
    vals.update(W=L.W, H=L.H,
                mlx=L.METERS[1]["x"] + L.METERS[1]["w"] + 8,
                mly=L.METERS[0]["y"] + 2,
                mly2=L.METERS[0]["y"] + 16)
    return CSS_HEAD % vals


# ------------------------------------------------------------------- ttl --
def build_ttl(ports):
    order = [c["sym"] for c in L.CONTROLS]
    order.sort(key=lambda s: ports[s]["index"])
    entries = []
    # NOTE: lv2:index inside modgui:port is the position in the GUI port list
    # (0..n-1), not the plugin's own port index -- mod-ui uses it to index the
    # array it sizes from the number of modgui:port entries, and silently drops
    # anything outside that range.
    for gui_index, sym in enumerate(order):
        p = ports[sym]
        entries.append(
            "\t\t[\n"
            "\t\t\tlv2:index {i} ;\n"
            "\t\t\tlv2:symbol \"{s}\" ;\n"
            "\t\t\tlv2:name \"{n}\" ;\n"
            "\t\t]".format(i=gui_index, s=sym, n=p["name"]))
    return """@prefix lv2:    <http://lv2plug.in/ns/lv2core#> .
@prefix modgui: <http://moddevices.com/ns/modgui#> .

# Web GUI for MOD hosts (mod-ui / MOD Dwarf / pi-Stomp).  Generated by
# tools/gen_modgui.py -- edit tools/layout.py and re-run rather than this file.

<{uri}>
\tmodgui:gui [
\t\ta modgui:Gui ;
\t\tmodgui:resourcesDirectory <modgui> ;
\t\tmodgui:iconTemplate <modgui/aether.html> ;
\t\tmodgui:javascript <modgui/aether.js> ;
\t\tmodgui:stylesheet <modgui/aether.css> ;
\t\tmodgui:screenshot <modgui/screenshot-aether.png> ;
\t\tmodgui:thumbnail <modgui/thumbnail-aether.png> ;
\t\tmodgui:brand "Dougal-s" ;
\t\tmodgui:label "Aether" ;
\t\tmodgui:model "Reverb" ;
\t\tmodgui:port
{ports} ;
\t] .
""".format(uri=PLUGIN_URI, ports=" ,\n".join(entries))


# ------------------------------------------------------------ screenshot --
def build_svg(ports):
    C = L.COL
    o = []
    a = o.append
    a('<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
      'viewBox="0 0 {w} {h}">'.format(w=L.W, h=L.H))
    a('<defs>')
    a('<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
      .format(a=C["bg2"], b=C["bg"]))
    a('<radialGradient id="knob" cx="50%" cy="34%">'
      '<stop offset="0" stop-color="#3a414d"/><stop offset="58%" stop-color="{f}"/>'
      '<stop offset="100%" stop-color="#22272f"/></radialGradient>'.format(f=C["knob_face"]))
    a('<linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="{m}"/><stop offset="1" stop-color="#27508a"/></linearGradient>'
      .format(m=C["meter"]))
    a('</defs>')
    a('<rect width="{w}" height="{h}" rx="6" fill="url(#bg)" stroke="{e}"/>'
      .format(w=L.W, h=L.H, e=C["edge"]))

    def txt(x, y, s, size=9, fill=None, anchor="middle", ls=1, weight="normal"):
        a('<text x="{x}" y="{y}" font-family="Helvetica,Arial,sans-serif" font-size="{sz}" '
          'letter-spacing="{ls}" text-anchor="{an}" font-weight="{fw}" fill="{f}">{t}</text>'
          .format(x=x, y=y, sz=size, ls=ls, an=anchor, fw=weight,
                  f=fill or C["label"], t=esc(s)))

    # header
    a('<rect x="0" y="0" width="{w}" height="34" fill="#20242c" stroke="{e}"/>'
      .format(w=L.W, e=C["edge"]))
    txt(16, 22, "AETHER", 15, C["text"], "start", 3, "700")
    txt(110, 22, "ALGORITHMIC REVERB", 9, C["dim"], "start", 2)


    for i, m in enumerate(L.METERS):
        a('<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#0a0c10" stroke="{e}"/>'
          .format(e=C["edge"], **m))
        fh = int(m["h"] * (0.42 if i == 0 else 0.36))
        a('<rect x="{x}" y="{y}" width="{w}" height="{fh}" fill="url(#fill)"/>'
          .format(x=m["x"], y=m["y"] + m["h"] - fh, w=m["w"], fh=fh))
    mlx = L.METERS[1]["x"] + L.METERS[1]["w"] + 8
    txt(mlx, L.METERS[0]["y"] + 10, "IN", 9, C["accent"], "start")
    txt(mlx, L.METERS[0]["y"] + 24, "OUT", 9, C["accent2"], "start")

    b = L.BYPASS
    a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{p}" stroke="{e}"/>'
      .format(p=C["panel2"], e=C["knob_edge"], **b))
    a('<circle cx="{cx}" cy="{cy}" r="5" fill="#67d08a"/>'
      .format(cx=b["x"] + b["w"] / 2, cy=b["y"] + 13))
    txt(b["x"] + b["w"] / 2, b["y"] + b["h"] - 5, "ON", 8, C["dim"])

    txt(24, 176, "SEEDS", 10, C["label"], "start", 2)

    for p in L.PANELS:
        if p.get("kind") in ("header", "seeds"):
            continue
        a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{p}" stroke="{e}"/>'
          .format(p=C["panel"], e=C["edge"], **p))
        txt(p["x"] + p["w"] / 2, p["y"] + 15, p["title"], 10, C["label"], "middle", 2)
    for p in L.SUBPANELS:
        a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{p}" stroke="{e}"/>'
          .format(p=C["panel2"], e=C["edge"], **p))
        txt(p["x"] + p["w"] / 2, p["y"] + 13, p["title"], 9, C["dim"], "middle", 2)
    defaults = {sym: p["default"] for sym, p in ports.items()}
    for g in L.FILTER_GRAPHS:
        a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{s}" stroke="{e}"/>'
          .format(x=g["x"], y=g["y"], w=g["w"], h=g["h"], s=C["screen"], e=C["edge"]))
        a('<g transform="translate({x},{y})">'.format(x=g["x"], y=g["y"]))
        a(graph_axes_svg(g)
          .replace('class="ae-grid ae-grid-zero"', 'stroke="#ffffff" stroke-opacity=".22"')
          .replace('class="ae-grid"', 'stroke="#ffffff" stroke-opacity=".10"')
          .replace('class="ae-axis-x"', 'fill="%s" font-size="8" text-anchor="middle" '
                   'font-family="Helvetica,Arial,sans-serif"' % C["dim"])
          .replace('class="ae-axis-y"', 'fill="%s" font-size="8" '
                   'font-family="Helvetica,Arial,sans-serif"' % C["dim"])
          .replace('class="ae-axis-unit ae-axis-unit-x"', 'fill="%s" font-size="7" '
                   'text-anchor="end" font-family="Helvetica,Arial,sans-serif"' % C["dim"])
          .replace('class="ae-axis-unit"', 'fill="%s" font-size="7" '
                   'font-family="Helvetica,Arial,sans-serif"' % C["dim"]))
        for c in g["curves"]:
            a('<path d="{d}" fill="none" stroke="{col}" stroke-width="1.6" '
              'stroke-linejoin="round"/>'.format(
                  d=response_path(g, c["filters"], defaults), col=C[c["color"]]))
        a('</g>')
        for ci, c in enumerate(g["curves"]):
            if c["label"]:
                txt(g["x"] + 8 + ci * 62, g["y"] + 15, c["label"], 9, C[c["color"]], "start")
    for v in L.VLABELS:
        a('<text x="0" y="0" transform="translate({x},{y}) rotate(-90)" '
          'font-family="Helvetica,Arial,sans-serif" font-size="9" letter-spacing="2" '
          'fill="{c}">{t}</text>'.format(x=v["x"] + 9, y=v["y"], c=C["dim"], t=esc(v["text"])))

    # controls
    for c in L.CONTROLS:
        p = ports[c["sym"]]
        lo, hi, dv = p["minimum"], p["maximum"], p["default"]
        log = any("logarithmic" in q for q in p["props"]) and lo > 0 and hi > 0
        if log:
            frac = (math.log(max(dv, lo)) - math.log(lo)) / (math.log(hi) - math.log(lo))
        else:
            frac = (dv - lo) / (hi - lo) if hi != lo else 0.0
        frac = min(1.0, max(0.0, frac))

        if c["kind"] == "knob":
            cx, cy, s = c["cx"], c["cy"], c["size"]
            r = s / 2
            a('<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#knob)" stroke="{e}"/>'
              .format(cx=cx, cy=cy, r=r, e=C["knob_edge"]))
            ang = math.radians(225 + frac * 270)
            ra = r + 3
            a('<path d="{d}" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="3"/>'
              .format(d=arc(cx, cy, ra, 225, 495)))
            if frac > 0.002:
                a('<path d="{d}" fill="none" stroke="{col}" stroke-width="3"/>'
                  .format(d=arc(cx, cy, ra, 225, 225 + frac * 270), col=C["accent"]))
            a('<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="2" '
              'stroke-linecap="round"/>'.format(
                  x1=cx + math.cos(ang) * r * 0.32, y1=cy + math.sin(ang) * r * 0.32,
                  x2=cx + math.cos(ang) * r * 0.74, y2=cy + math.sin(ang) * r * 0.74,
                  c=C["pointer"]))
            txt(cx, cy + r + 12, c["label"], 9, C["label"])
            txt(cx, cy + r + 23, fmt_value(dv, p), 9, C["dim"])

        elif c["kind"] == "fader":
            a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="#0d1014" '
              'stroke="{e}"/>'.format(e=C["edge"], **c))
            fh = c["h"] * frac
            a('<rect x="{x}" y="{y}" width="{w}" height="{fh}" fill="url(#fill)"/>'
              .format(x=c["x"], y=c["y"] + c["h"] - fh, w=c["w"], fh=fh))
            txt(c["x"] + c["w"] / 2, c["y"] - 6, c["label"], 9, C["label"])
            txt(c["x"] + c["w"] / 2, c["y"] + c["h"] + 14, fmt_value(dv, p), 9, C["dim"])

        elif c["kind"] == "toggle":
            on = dv >= 0.5
            a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{f}" stroke="{e}"/>'
              .format(f="#2a3d52" if on else C["panel2"],
                      e=C["accent"] if on else C["knob_edge"], **c))
            txt(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 3, c["label"], 9,
                "#dce6f2" if on else C["dim"])

        elif c["kind"] == "number":
            a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="#0d1014" '
              'stroke="{e}"/>'.format(e=C["edge"], **c))
            txt(c["x"] + c["w"] / 2, c["y"] - 3, c["label"], 8, C["label"])
            txt(c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 4, fmt_value(dv, p), 10, C["text"])

        elif c["kind"] == "select":
            a('<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="#0d1014" '
              'stroke="{e}"/>'.format(e=C["knob_edge"], **c))
            txt(c["x"], c["y"] - 4, c["label"], 8, C["label"], "start")
            txt(c["x"] + 6, c["y"] + c["h"] / 2 + 4, c["options"][int(dv)][1], 10,
                C["text"], "start")

    a('</svg>')
    return "\n".join(o)


def arc(cx, cy, r, a0, a1):
    x0, y0 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
    x1, y1 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
    large = 1 if (a1 - a0) > 180 else 0
    return "M{:.2f},{:.2f} A{r},{r} 0 {lg} 1 {:.2f},{:.2f}".format(x0, y0, x1, y1, r=r, lg=large)


UNIT_SUFFIX = {"pc": "%", "ms": " ms", "hz": " Hz", "db": " dB", "coef": ""}


def fmt_value(v, port):
    integer = any("integer" in p for p in port["props"])
    toggled = any("toggled" in p for p in port["props"])
    if toggled:
        return "ON" if v >= 0.5 else "OFF"
    suffix = UNIT_SUFFIX.get(port["unit"] or "", "")
    if integer or abs(v) >= 1000:
        return "{:d}{}".format(int(round(v)), suffix)
    return "{:.2f}{}".format(v, suffix).replace(".00", ".0")


# --------------------------------------------------------------- preview --
PREVIEW_SHIM = r"""
/* A very small stand-in for the parts of mod-ui the GUI touches, so the real
   aether.html / aether.css / aether.js can be opened in any browser. */
(function () {
    function $(sel, root) { return (root || document).querySelector(sel); }

    function fmt(p, v) {
        if (p.toggled) { return v >= 0.5 ? "ON" : "OFF"; }
        if (p.zero && v === 0) { return p.zero; }
        var suffix = {pc: " %", ms: " ms", hz: " Hz", db: " dB", coef: ""}[p.unit] || "";
        if (p.integer || Math.abs(v) >= 1000) { return Math.round(v) + suffix; }
        return v.toFixed(2) + suffix;
    }

    function frac(p, v) {
        if (p.log && p.min > 0 && p.max > 0) {
            return (Math.log(Math.max(v, p.min)) - Math.log(p.min)) /
                   (Math.log(p.max) - Math.log(p.min));
        }
        return p.max === p.min ? 0 : (v - p.min) / (p.max - p.min);
    }

    /* mod-ui's film widget, widgetRotation branch. */
    function setRotation(el, p, v) {
        var steps = Math.round(frac(p, v) * 270);
        el.style.transform = "rotate(" + (steps - 135) + "deg)";
    }

    var root = $(".aether");

    /* The plugin ships with every filter bypassed, which would leave this
       page showing flat lines and no handles, so the preview engages them. */
    var PREVIEW_STATE = {
        early_low_cut_enabled: 1, early_low_cut_cutoff: 120,
        early_high_cut_enabled: 1, early_high_cut_cutoff: 9000,
        late_low_shelf_enabled: 1, late_low_shelf_cutoff: 180,
        late_low_shelf_gain: -8,
        late_high_shelf_enabled: 1, late_high_shelf_cutoff: 2500,
        late_high_shelf_gain: -12,
        late_high_cut_enabled: 1, late_high_cut_cutoff: 7000
    };
    Object.keys(PREVIEW_STATE).forEach(function (k) {
        if (PORTS[k]) { PORTS[k]["default"] = PREVIEW_STATE[k]; }
    });

    Object.keys(PORTS).forEach(function (sym) {
        var p = PORTS[sym], v = p["default"];
        var ctl = root.querySelector('[mod-role="input-control-port"][mod-port-symbol="' + sym + '"]');
        var val = root.querySelector('[mod-role="input-control-value"][mod-port-symbol="' + sym + '"]');
        if (val) { val.textContent = fmt(p, v); }
        if (!ctl) { return; }
        if (ctl.tagName === "SELECT") { ctl.value = String(v); }
        else if (p.toggled) { ctl.classList.add(v >= 0.5 ? "on" : "off"); }
        else if (ctl.classList.contains("ae-knob-dial")) { setRotation(ctl, p, v); }
    });

    var led = $('[mod-role="bypass-light"]', root);
    if (led) { led.classList.add("on"); }

    /* minimal jQuery shim: enough for aether.js */
    function wrap(nodes) {
        var o = {
            length: nodes.length,
            attr: function (k) { return nodes[0] && nodes[0].getAttribute(k); },
            hasClass: function (c) { return !!nodes[0] && nodes[0].classList.contains(c); },
            find: function (sel) {
                var out = [];
                nodes.forEach(function (n) {
                    Array.prototype.push.apply(out, n.querySelectorAll(sel));
                });
                return wrap(out);
            },
            css: function (k, v) { nodes.forEach(function (n) { n.style[k] = v; }); return o; },
            each: function (fn) { nodes.forEach(function (n) { fn.call(n); }); return o; }
        };
        nodes.forEach(function (n, i) { o[i] = n; });
        return o;
    }

    var icon = wrap([root]);
    icon.find = function (sel) {
        return wrap(Array.prototype.slice.call(root.querySelectorAll(sel)));
    };
    var ports = Object.keys(PORTS).map(function (s) {
        return {symbol: s, value: PORTS[s]["default"]};
    });
    var funcs = {
        set_port_value: function (symbol, value) {
            var p = PORTS[symbol];
            if (!p) { return; }
            var val = root.querySelector('[mod-role="input-control-value"]'
                + '[mod-port-symbol="' + symbol + '"]');
            if (val) { val.textContent = fmt(p, value); }
            var ctl = root.querySelector('[mod-role="input-control-port"]'
                + '[mod-port-symbol="' + symbol + '"]');
            if (ctl && ctl.classList.contains('ae-knob-dial')) { setRotation(ctl, p, value); }
        }
    };

    AETHER_JS({type: "start", ports: ports, icon: icon, data: {}}, funcs);
})();
"""


def build_preview(ports):
    import json
    cns = "_preview"
    html = build_html(ports).replace("{{{cns}}}", cns)
    css = build_css().replace("{{{cns}}}", cns)
    js = open(os.path.join(OUTDIR, "aether.js"), encoding="utf-8").read()

    data = {}
    for sym, p in ports.items():
        props = " ".join(p["props"])
        data[sym] = dict(min=p["minimum"], max=p["maximum"],
                         default=p["default"], unit=p["unit"] or "",
                         integer="integer" in props, toggled="toggled" in props,
                         log="logarithmic" in props, zero=p.get("zero_label"))

    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<title>Aether MOD GUI preview</title>\n"
        "<!-- Generated by tools/gen_modgui.py. Open in any browser to see the\n"
        "     MOD GUI exactly as mod-ui renders it, with every port at its\n"
        "     default value. Nothing here ships in the LV2 bundle. -->\n"
        "<style>\nbody { margin:0; padding:24px 112px; background:#0d0f13; }\n" + css +
        "/* preview only: mod-ui draws the real connectors */\n"
        ".mod-audio-input, .mod-audio-output { width:88px; height:34px;"
        " border:1px dashed #4a5260; border-radius:3px; color:#79818f;"
        " font:9px Helvetica,Arial,sans-serif; line-height:34px; text-align:center; }\n"
        ".mod-audio-input::after { content:'IN \\2192'; }\n"
        ".mod-audio-output::after { content:'\\2192 OUT'; }\n" +
        "</style>\n</head>\n<body>\n" + html +
        "<script>\nvar PORTS = " + json.dumps(data, indent=1) + ";\n"
        "var AETHER_JS = " + js.rstrip().rstrip(";") + ";\n" + PREVIEW_SHIM +
        "</script>\n</body>\n</html>\n")


# ------------------------------------------------------------------ main --
def main():
    ports = parse_ports(TTL_IN)
    missing = [c["sym"] for c in L.CONTROLS if c["sym"] not in ports]
    if missing:
        sys.exit("layout references unknown ports: " + ", ".join(missing))
    extra = sorted(set(ports) - {c["sym"] for c in L.CONTROLS})
    if extra:
        sys.exit("control ports missing from the layout: " + ", ".join(extra))

    os.makedirs(OUTDIR, exist_ok=True)
    write(os.path.join(OUTDIR, "aether.html"), build_html(ports))
    write(os.path.join(OUTDIR, "aether.css"), build_css())
    write(os.path.join(ROOT, "resources", "modgui.ttl"), build_ttl(ports))

    write(os.path.join(HERE, "modgui-preview.html"), build_preview(ports))

    svg_path = os.path.join(OUTDIR, "screenshot-aether.svg")
    write(svg_path, build_svg(ports))
    rasterise(svg_path, os.path.join(OUTDIR, "screenshot-aether.png"), L.W)
    rasterise(svg_path, os.path.join(OUTDIR, "thumbnail-aether.png"), 256)
    print("generated {} controls".format(len(L.CONTROLS)))


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", os.path.relpath(path, ROOT))


def rasterise(svg, png, width):
    try:
        subprocess.run(["rsvg-convert", "-w", str(width), "-o", png, svg], check=True)
        print("wrote", os.path.relpath(png, ROOT))
    except (OSError, subprocess.CalledProcessError) as exc:
        print("warning: could not rasterise {} ({}); keeping existing PNG".format(png, exc))


if __name__ == "__main__":
    main()
