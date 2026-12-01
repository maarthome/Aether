# -*- coding: utf-8 -*-
"""Single source of truth for the Aether MOD GUI layout.

Coordinates are in CSS pixels on a 1460 x 600 canvas and are shared by the
icon template, the stylesheet and the generated screenshot, so the three can
never drift apart.
"""

W, H = 1460, 600

# ---------------------------------------------------------------- palette --
COL = {
    "bg":        "#15171c",
    "bg2":       "#1b1e25",
    "panel":     "#20242c",
    "panel2":    "#262b34",
    "edge":      "#2f3540",
    "screen":    "#0b0d11",
    "text":      "#c6ccd8",
    "dim":       "#79818f",
    "label":     "#9aa3b2",
    "accent":    "#5c8fb8",
    "accent2":   "#b8616b",
    "meter":     "#3f7fd0",
    "knob_face": "#2b313b",
    "knob_edge": "#434a57",
    "pointer":   "#dfe5ef",
}

# ------------------------------------------------------------------ frame --
PANELS = [
    dict(x=10,   y=8,   w=1440, h=142, title=None,                  kind="header"),
    dict(x=10,   y=156, w=1440, h=42,  title=None,                  kind="seeds"),
    dict(x=10,   y=204, w=74,   h=388, title="DRY"),
    dict(x=90,   y=204, w=170,  h=388, title="PREDELAY"),
    dict(x=266,  y=204, w=560,  h=388, title="EARLY REFLECTIONS"),
    dict(x=832,  y=204, w=618,  h=388, title="LATE REVERBERATIONS"),
]

# Sub-frames drawn inside the big panels (purely decorative grouping).
SUBPANELS = [
    dict(x=490,  y=248, w=252, h=338, title="DIFFUSION"),
    dict(x=286,  y=424, w=186, h=162, title="FILTERS"),
    dict(x=846,  y=240, w=310, h=178, title="DELAY"),
    dict(x=846,  y=426, w=310, h=166, title="DIFFUSION"),
    dict(x=1164, y=368, w=236, h=224, title="FILTERS"),
]

# -------------------------------------------------------------- controls --
# kind: knob | fader | toggle | number | select
CONTROLS = [
    # --- header -----------------------------------------------------------
    dict(sym="mix",                       kind="knob",   cx=1390, cy=86,  size=58, label="MIX"),

    # --- seed row ---------------------------------------------------------
    dict(sym="tap_seed",                  kind="number", x=92,   y=164, w=92, h=26, label="TAPS"),
    dict(sym="early_diffusion_seed",      kind="number", x=192,  y=164, w=92, h=26, label="EARLY DIFF"),
    dict(sym="delay_seed",                kind="number", x=292,  y=164, w=92, h=26, label="DELAY"),
    dict(sym="late_diffusion_seed",       kind="number", x=392,  y=164, w=92, h=26, label="LATE DIFF"),
    dict(sym="interpolate",               kind="toggle", x=500,  y=164, w=112, h=26, label="INTERPOLATE"),

    # --- dry --------------------------------------------------------------
    dict(sym="dry_level",                 kind="fader",  x=36,   y=252, w=22, h=300, label="LEVEL"),

    # --- predelay ---------------------------------------------------------
    dict(sym="width",                     kind="knob",   cx=152, cy=292, size=56, label="WIDTH"),
    dict(sym="predelay",                  kind="knob",   cx=152, cy=420, size=56, label="PREDELAY"),
    dict(sym="predelay_level",            kind="fader",  x=224,  y=252, w=22, h=300, label="LEVEL"),

    # --- early reflections ------------------------------------------------
    dict(sym="early_taps",                kind="knob",   cx=330, cy=288, size=50, label="TAPS"),
    dict(sym="early_tap_length",          kind="knob",   cx=430, cy=288, size=50, label="LENGTH"),
    dict(sym="early_tap_mix",             kind="knob",   cx=330, cy=378, size=50, label="MIX"),
    dict(sym="early_tap_decay",           kind="knob",   cx=430, cy=378, size=50, label="DECAY"),

    dict(sym="early_low_cut_cutoff",      kind="number", x=296,  y=502, w=80, h=24, label="LOW"),
    dict(sym="early_high_cut_cutoff",     kind="number", x=382,  y=502, w=80, h=24, label="HIGH"),
    dict(sym="early_low_cut_enabled",     kind="toggle", x=296,  y=548, w=80, h=26, label="LOW"),
    dict(sym="early_high_cut_enabled",    kind="toggle", x=382,  y=548, w=80, h=26, label="HIGH"),

    dict(sym="early_diffusion_stages",    kind="knob",   cx=552, cy=318, size=50, label="STAGES"),
    dict(sym="early_diffusion_feedback",  kind="knob",   cx=676, cy=318, size=50, label="FEEDBACK"),
    dict(sym="early_diffusion_delay",     kind="knob",   cx=552, cy=424, size=50, label="DELAY"),
    dict(sym="early_diffusion_mod_rate",  kind="knob",   cx=676, cy=424, size=50, label="RATE"),
    dict(sym="early_diffusion_mod_depth", kind="knob",   cx=552, cy=528, size=50, label="DEPTH"),
    dict(sym="early_diffusion_drive",     kind="knob",   cx=676, cy=528, size=50, label="DRIVE"),

    dict(sym="early_level",               kind="fader",  x=788,  y=252, w=22, h=300, label="LEVEL"),

    # --- late reverberations ---------------------------------------------
    dict(sym="late_order",                kind="select", x=1276, y=212, w=118, h=24, label="ROUTING",
         options=[("0", "PRE"), ("1", "POST")]),

    dict(sym="late_delay_line_feedback",  kind="knob",   cx=905,  cy=294, size=46, label="FEEDBACK"),
    dict(sym="late_Delay",                kind="knob",   cx=1000, cy=294, size=46, label="DELAY"),
    dict(sym="late_delay_mod_rate",       kind="knob",   cx=1095, cy=294, size=46, label="RATE"),
    dict(sym="late_delay_lines",          kind="knob",   cx=905,  cy=368, size=42, label="LINES"),
    dict(sym="late_delay_mod_depth",      kind="knob",   cx=1000, cy=368, size=42, label="DEPTH"),

    dict(sym="late_diffusion_feedback",   kind="knob",   cx=905,  cy=472, size=44, label="FEEDBACK"),
    dict(sym="late_diffusion_delay",      kind="knob",   cx=1000, cy=472, size=44, label="DELAY"),
    dict(sym="late_diffusion_mod_rate",   kind="knob",   cx=1095, cy=472, size=44, label="RATE"),
    dict(sym="late_diffusion_stages",     kind="knob",   cx=905,  cy=542, size=40, label="STAGES"),
    dict(sym="late_diffusion_mod_depth",  kind="knob",   cx=1000, cy=542, size=40, label="DEPTH"),

    dict(sym="seed_crossmix",             kind="knob",   cx=1222, cy=292, size=54, label="CROSSMIX"),
    dict(sym="late_diffusion_drive",      kind="knob",   cx=1336, cy=292, size=54, label="DRIVE"),

    dict(sym="late_low_shelf_cutoff",     kind="number", x=1174, y=470, w=68, h=24, label="LS FREQ"),
    dict(sym="late_high_shelf_cutoff",    kind="number", x=1250, y=470, w=68, h=24, label="HS FREQ"),
    dict(sym="late_high_cut_cutoff",      kind="number", x=1326, y=470, w=68, h=24, label="HC FREQ"),
    dict(sym="late_low_shelf_gain",       kind="number", x=1174, y=522, w=68, h=24, label="LS GAIN"),
    dict(sym="late_high_shelf_gain",      kind="number", x=1250, y=522, w=68, h=24, label="HS GAIN"),

    dict(sym="late_low_shelf_enabled",    kind="toggle", x=1174, y=558, w=68, h=26, label="LS"),
    dict(sym="late_high_shelf_enabled",   kind="toggle", x=1250, y=558, w=68, h=26, label="HS"),
    dict(sym="late_high_cut_enabled",     kind="toggle", x=1326, y=558, w=68, h=26, label="HC"),

    dict(sym="late_level",                kind="fader",  x=1414, y=252, w=22, h=300, label="LEVEL"),
]

# Decorative, non-interactive pieces.
ANALYSER = dict(x=24,  y=42, w=1186, h=100)
METERS   = [dict(x=1222, y=42, w=12, h=100), dict(x=1240, y=42, w=12, h=100)]
BYPASS   = dict(x=1300, y=58, w=44, h=44)
FILTER_GRAPHS = [
    dict(x=294,  y=446, w=170, h=38),
    dict(x=1174, y=392, w=220, h=52),
]
VLABELS = []
