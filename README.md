# Aether

[![Automated builds](https://github.com/Dougal-s/Aether/workflows/Automated%20builds/badge.svg?branch=master&event=push)](https://github.com/Dougal-s/Aether/actions/workflows/build.yml?query=branch%3Amaster)

![screenshot of the Aether UI](screenshot.png)

Aether is an algorithmic reverb LV2 plugin based on [Cloudseed](https://github.com/ValdemarOrn/CloudSeed).

For a quick overview of the user interface and controls, please refer to the [user manual](usermanual/USERMANUAL.md).

For a more technical overview of the plugin architecture, please refer to:
https://github.com/ValdemarOrn/CloudSeed/tree/master/Documentation

## Contents
* [Downloads](#Downloads)
* [Interfaces](#interfaces)
	* [MOD GUI](#mod-gui)
	* [Axes and units](#axes-and-units)
	* [Editing the MOD GUI](#editing-the-mod-gui)
	* [The seeds](#the-seeds)
* [Presets](#presets)
* [Building](#Building)
	* [Dependencies](#dependencies)
	* [Compiling](#compiling)
	* [Raspberry Pi](#raspberry-pi)
	* [Additional Options](#additional-options)
	* [Installing](#installing)

## Downloads
Binaries from the latest release can be found under [releases](https://github.com/Dougal-s/Aether/releases), while binaries from the master branch can be found under the [actions tab](https://github.com/Dougal-s/Aether/actions/workflows/build.yml?query=branch%3Amaster).

## Interfaces

This branch (`My_Adaption`) ships the plugin with **two** user interfaces in the
same bundle. Hosts pick whichever they can show, so one build covers everything:

| Interface | LV2 type | Used by |
| --------- | -------- | ------- |
| Native GUI (the spectrum analyser window) | `ui:X11UI` on Linux, `ui:CocoaUI` on macOS, `ui:WindowsUI` on Windows | Ardour, Carla, Reaper, Qtractor, ... |
| MOD web GUI | `modgui:gui` | mod-host + mod-ui, MOD Duo/Dwarf, pi-Stomp |

Neither gets in the other's way: a host that cannot open a web GUI uses the
native one, and mod-ui — which ignores `ui:ui` entirely — now has a GUI to show
instead of falling back to a generic list of sliders.

`BUILD_GUI=OFF` now also leaves the native UI out of `aether.ttl`, both the
`ui:ui` line on the plugin and the `ui:X11UI` description at the end of the
file. Previously it dropped `aether_ui.so` but still advertised it, so the
bundle pointed at a binary that was not there. A host that draws its own
control pages — the Zynthian — should get such a build; see
[Raspberry Pi](#raspberry-pi).

### MOD GUI

The web GUI lives in `aether.lv2/modgui` and is described by
`aether.lv2/modgui.ttl`, which `manifest.ttl` pulls in via `rdfs:seeAlso`:

```
aether.lv2/
├── manifest.ttl
├── aether.ttl                      # plugin + native UI
├── modgui.ttl                      # MOD GUI description, all 47 control ports
├── aether_dsp.so
├── aether_ui.so                    # native X11/Cocoa/Windows GUI
└── modgui/
    ├── aether.html                 # icon template
    ├── aether.css                  # stylesheet
    ├── aether.js                   # fader fills and knob arcs
    ├── screenshot-aether.png
    └── thumbnail-aether.png
```

It lays the controls out in the same groups as the native GUI — dry, predelay,
early reflections with their diffusion and filter blocks, late reverberations
with the delay, diffusion and shelf/cut blocks, plus the seed row — and every
one of the plugin's 47 control ports is reachable from the panel.

The analyser strip across the top is decorative. Aether streams its spectrum
over the atom `notify` port, and a MOD web GUI can only read control ports, so
there is nothing for it to draw; use the native GUI when you want the live
analyser.

### Axes and units

Every graph in both GUIs plots **frequency on the horizontal axis** (log, with
labelled Hz ticks) and **dB on the vertical axis**:

| Graph | Horizontal | Vertical |
| ----- | ---------- | -------- |
| Native GUI spectrum analyser | 15 Hz – 22 kHz, log | 0 to −60 dB |
| Native GUI early/late filter curves | 10 Hz – 32 kHz, log (the shader overscans the 15 Hz – 22 kHz range) | +7 to −24 dB |
| MOD GUI response plots | 20 Hz – 20 kHz, log | +12 to −36 dB |

Control read-outs already carry their units (Hz, ms, dB, %). The four dials
without one — TAPS, STAGES, DELAYLINES and DECAY — are counts and a ratio, so
they have no unit to show.

The MOD GUI's three plots are **live**: the curves are computed in
`aether.js` from the current cutoff, gain and enable values using the same
maths as the plugin's GL shader, so the axes describe real data rather than
decoration. The wide plot at the top draws the early and late paths as two
curves rather than one, because those filters sit on different signal paths
and multiplying them would show a response no signal actually gets.

The curves carry draggable handles, one per filter, matching the native GUI's
gesture: drag sideways for the cutoff frequency, up and down for shelf gain
where the filter has one. Ctrl (or Cmd) drags finely, Shift resets that
filter to its defaults, and a handle only appears while its filter is
switched on. mod-ui has no widget for a control that moves two ports at once,
so `aether.js` drives these itself and writes back through
`funcs.set_port_value()`.

It cannot show a live input/output spectrum the way the native GUI does:
Aether streams that over its atom `notify` port, and a MOD web GUI can only
read control ports. Use the native GUI when you want the analyser.

### The seeds

Aether's reverb is built from randomly generated numbers rather than fixed
tables, and the four seed values choose which random numbers. Each drives a
different part, so changing one re-rolls that part and leaves the rest alone:

| Seed | What it generates |
| ---- | ----------------- |
| TAPS | The early reflection pattern: the gap before each tap (a running sum of random numbers, scaled by LENGTH) and how loud each one is (the DECAY curve times a random amount) |
| EARLY DIFF | The early diffusion all-pass stage lengths, and each stage's own modulation depth and rate within the limits the DELAY, DEPTH and RATE knobs set |
| DELAY | The lengths of the late reverb's delay lines — the tank's resonant character and the pitch of its tail |
| LATE DIFF | The same as EARLY DIFF, for the late diffusion stages |

They are plain integers from 1 to 99999 with no inherent order: 5000 is not
"more" than 4999, just different. Two rooms of the same size with different
seeds sound like two different rooms. Changing one is an audible jump, not a
sweep, which is why they are marked `causesArtifacts` — step them while
nothing is sounding, or accept the glitch.

**CROSSMIX** decides how much the left and right channels share those random
numbers, and it runs the opposite way to most width controls:

* **0%** — the two channels use completely different random sequences. Widest.
* **100%** — both channels sit at the midpoint of the same blend, so left and
  right are identical. Narrowest.

The default is 80%, which is fairly correlated. The large presets here use
0–10% for width, the small ones leave it near the default.

**INTERPOLATE** turns on fractional-delay reads in the diffusers, so the
modulated delay lines glide instead of stepping between samples. On costs a
little CPU and is what you want when the modulation is audible; off is
cheaper.

### CPU cost

Aether is a Cloudseed-style tank, and its cost tracks the structure rather
than the room size:

| Parameter | Effect on CPU |
| --------- | ------------- |
| `LINES` (late delay lines, 1–12, default 3) | The biggest lever. Each line is a delay plus its own diffusion chain, so cost scales roughly with the count |
| `STAGES` (diffusion, 0–8, on both early and late) | Multiplies against the line count — 12 lines × 8 stages is 32× the work of 3 × 8 off |
| `INTERPOLATE` | Fractional-delay reads in every diffuser stage; cheaper off |
| `TAPS` (1–50) | One read per tap, early reflections only |

The large presets here are deliberately heavy — Nebula and Event Horizon run
12 delay lines against the default 3 — so 40% of a core on a Pi is expected
from those and not from Aether at rest. Dropping `LINES` is the first thing
to try; the difference between 12 and 6 is far more audible on the CPU meter
than in the tail.

`build-lv2-pi.sh` also passes `-mcpu=native` now. Upstream sets `-msse3` on
x86 but nothing at all on aarch64, so the DSP was being built for the generic
armv8-a baseline instead of the Pi's own core.

On aarch64 `-mcpu=` sets the instruction set *and* the scheduling, so on a
Pi 5 this builds for Cortex-A76 and ARMv8.2-A rather than baseline ARMv8-A —
it can emit instructions the baseline does not have. The build prints what
`native` resolved to:

```
==> CPU tuning: -mcpu=native  -mcpu=cortex-a76
```

That makes the binary specific to the core it was built on. Everything here
is a Pi 5, so a bundle built on the dev Pi runs on the pi-Stomp and the
Zynthian unchanged — but a Pi 4 (Cortex-A72) would fault on it. Build on the
oldest target, or name the core explicitly, if that ever stops being true.
It is dropped automatically if the compiler rejects it:

```bash
JOBS=4 CPU_TUNE= ./build-lv2-pi.sh              # no CPU tuning
JOBS=4 CPU_TUNE=-mcpu=cortex-a76 ./build-lv2-pi.sh   # explicit, for cross-builds
```

### Adjusting them

The seeds are ordinary control ports, so everything that touches a parameter
can touch them — the native GUI's seed row, the MOD GUI's SEEDS boxes (drag
the label above a box, or click the number and type), a host's generic
controls, MIDI learn, and automation.

## Presets

The bundle ships ten factory presets — five short spaces and five very large
ones:

| Short | Universe wide |
| ----- | ------------- |
| Drum Booth | Cathedral |
| Tight Room | Glacier |
| Vocal Plate | Nebula |
| Wood Chamber | Event Horizon |
| Slapback Ambience | Deep Space Wash |

They are ordinary LV2 control-port presets, so every host loads them from its
own preset menu — Ardour, Carla, mod-ui's settings panel (the gear on the
pedal, not the icon: mod-ui renders a plugin's icon before it knows the preset
list, so an in-icon selector is not possible) and the Zynthian's preset page.
Saving your own works the same way: Aether has no state beyond its control
ports, so hosts can store and recall a user preset without the plugin needing
to do anything.

Each preset writes all 47 control ports, so recalling one fully defines the
sound rather than leaving whatever the previous preset set.

### Importing a preset you saved on a device

A preset saved from the MOD GUI exists only on that device — mod-ui writes it
as an LV2 preset bundle under `~/.lv2` and nothing else ever sees it, so it
will not appear on the Zynthian. `tools/import_preset.py` pulls it back here
and turns it into a factory preset, which ships to both:

```bash
python3 tools/import_preset.py --list
python3 tools/import_preset.py --all
python3 tools/gen_presets.py
JOBS=4 ./build-lv2-pi.sh --all --zyn-enable --pistomp-reload
```

`--name "Big Hall"` imports just one. Imported presets land in
`tools/presets_user.py`, kept apart from the curated ones in
`tools/presets.py` but generated into the bundle identically, and re-importing
the same name updates its entry rather than adding a second. Only values that
differ from the plugin's defaults are recorded, so the entry reads as a
description of the preset rather than a dump of 47 numbers.

`--host` and `--lv2-dir` point it somewhere else; the defaults are
`pistomp@pistomp.local` and `~/.lv2`, which is mod-ui's `MOD_USER_PLUGINS_DIR`.

### Editing the presets

```bash
# edit tools/presets.py, then
python3 tools/gen_presets.py
```

A preset lists only what it changes; the rest come from the plugin's defaults.
Every value is checked against the port's range and type in
`resources/aether.ttl.in` first, so an out-of-range number, a misspelled port
or a fractional value on an integer port stops generation instead of quietly
producing a preset the host clamps to something else.

`BUILD_PRESETS=OFF` leaves them out of the bundle.

### Editing the MOD GUI

`resources/modgui/*`, `resources/modgui.ttl` and the screenshots are all
generated from one coordinate table so they cannot drift apart:

```bash
# edit tools/layout.py, then
python3 tools/gen_modgui.py
```

That reads the port list straight out of `resources/aether.ttl.in`, so a port
added to the plugin has to be given a place in `tools/layout.py` or the
generator stops with an error.

It also writes `tools/modgui-preview.html`, a self-contained page that renders
the real template, stylesheet and script with every port at its default value.
Open it in a browser to check a layout change without reinstalling the bundle
or restarting mod-ui.

> Regenerating needs `rsvg-convert` (`librsvg2-bin`) for the PNGs. Without it
> the HTML/CSS/TTL are still written and the existing PNGs are left alone.

## Building

### Dependencies

**Build Tools**

| Tool  | Version |
| ----- | ------- |
| CMake | >= 3.10 |

**Compiler**

| Compiler | Version |
| -------- | ------- |
| g++      | >=9.0  |
| clang++  | >=10.0  |
| AppleClang  | >=12.0  |
| msvc     | >=19.29 |

**Libraries**

| Library | Deb Package  |
| ------- | ------------ |
| X11     | `libx11-dev` |
| OpenGL  | `libgl1-mesa-dev` `libglu1-mesa-dev` |

**Ubuntu/Debian**
```bash
sudo apt install cmake g++-10 libx11-dev libgl1-mesa-dev libglu1-mesa-dev
```

**MacOS**
* Should work as it is.

**Windows**
* Install Visual Studio Community from: https://visualstudio.microsoft.com/vs/community/
* Install CMake from: https://cmake.org/download/
* Install Git from: https://git-scm.com/download/win

### Compiling

First clone the repository and create the build directory using:
```bash
git clone --recurse-submodules -j4 https://github.com/Dougal-s/Aether.git
cd Aether
mkdir build && cd build
```

Then compile the plugin using:

**Linux/MacOS**
```bash
cmake .. -DCMAKE_BUILD_TYPE="Release"
make -j4
```
> Some systems may default to an older version of the compiler causing compilation errors. To fix this, clear the build directory and then run `cmake ..` with the `CXX` environment variable set to the newer compiler (e.g. `g++-10` or `clang++-10`)

**Windows**
```bash
cmake -G "Visual Studio 16 2019" ..
cmake --build . --config=release -j4
```

### Raspberry Pi

`build-lv2-pi.sh` wraps the steps above for a Pi (tested on a Pi 5 running
trixie, aarch64), installs the finished bundle and can push it straight to a
pi-Stomp and/or a Zynthian:

```bash
git clone https://github.com/maarthome/Aether.git
cd Aether
git checkout My_Adaption
JOBS=4 ./build-lv2-pi.sh
```

That pulls the needed submodules, builds with 4 jobs and installs to `~/.lv2`
on the machine it runs on. Nothing is copied anywhere else unless you ask:

```bash
JOBS=4 ./build-lv2-pi.sh --pistomp          # build, install locally, copy to the pi-Stomp
JOBS=4 ./build-lv2-pi.sh --zynthian         # ... to the Zynthian
JOBS=4 ./build-lv2-pi.sh --all              # both
JOBS=4 ./build-lv2-pi.sh --all --no-local   # both devices, skip the local install
```

All three targets get the same full bundle, X11 GUI included, so `--all` is a
single build. `ZYNTHIAN_BUILD_GUI=OFF` gives the Zynthian a copy without the
native UI instead (DSP + MOD GUI only), built separately into
`build-zynthian/` because that is a different `aether.ttl`:

```bash
JOBS=4 ZYNTHIAN_BUILD_GUI=OFF ./build-lv2-pi.sh --all
```

#### Soundshed Guitar

Soundshed's Plugin Host does not scan the LV2 directories — it adds a plugin
from a file you pick, and for an LV2 bundle that file is `manifest.ttl`. So
nothing needs deploying: a plain local build already puts Aether where
Soundshed can reach it.

```bash
JOBS=4 ./build-lv2-pi.sh
```

Then in Soundshed's Plugin Host, choose:

```
~/.lv2/aether.lv2/manifest.ttl
```

Picking the folder itself is rejected, and so is `aether_dsp.so` on its own —
it has to be the manifest. The script prints the path after a local install.

#### Turning the native GUI off on the Zynthian

The GUI is the expensive part of running Aether on a Pi, by a wide margin:
rendering the window and then re-encoding every frame for VNC costs far more
than the reverb. Measured on a Zynthian, the engine sits around 3% of a core
headless and around 35% with the X11 GUI showing.

Zynthian decides which to launch from one field — the engine's `UI` entry in
`/zynthian/config/engine_config.json`, which it fills by looking for `X11UI`
in the plugin's TTL when it scans. Clearing that field runs Aether headless
while every other plugin keeps its GUI, unlike switching the VNC server off,
which takes the GUI away from all of them:

```bash
./tools/zyn_native_gui.sh status
./tools/zyn_native_gui.sh off
./tools/zyn_native_gui.sh on
```

It takes effect the next time the engine starts, so reload the processor
afterwards; a running Aether keeps the mode it started with. `ZYNTHIAN_HOST`
and `ZYNTHIAN_ENGINE_CONFIG` override the defaults.

Note that `--zyn-enable` rewrites the engines database, which sets `UI` back
to `X11UI`. Run the script again after a deploy if you want it off.

#### Capping the GUI frame rate

Rather than switching the GUI off entirely, it can be made cheaper. The host
calls the UI's idle callback at its own rate — jalv uses 60 Hz — and the
window used to repaint in full every single time, whether or not anything had
changed. Redraws are now capped: **20 fps in a Pi build** (`GUI_GL31`), 30 elsewhere.
Nothing needs configuring for that — rebuild and it applies.

`AETHER_UI_FPS` changes it without rebuilding. The variable is read by the
process that draws the window, so it has to be set for whatever launches the
UI, not in whichever shell you happen to be in.

Trying a value by hand, over ssh on the Zynthian:

```bash
DISPLAY=:1 AETHER_UI_FPS=10 jalv.gtk3 http://github.com/Dougal-s/Aether
```

Making it stick for the engines zynthian launches itself — jalv inherits the
zynthian service's environment, so it goes in a systemd drop-in:

```bash
sudo mkdir -p /etc/systemd/system/zynthian.service.d
printf '[Service]\nEnvironment=AETHER_UI_FPS=10\n' | sudo tee /etc/systemd/system/zynthian.service.d/aether.conf
sudo systemctl daemon-reload && sudo systemctl restart zynthian
```

A drop-in survives zynthian's own updates, which rewrite `zynthian.service`
itself from a template. `AETHER_UI_FPS=0` removes the cap entirely.

Event handling is not rate limited, so the window stays responsive to the
mouse whatever the frame rate.

#### Window size

The other half of the same cost. Both the GL fill and the VNC encoding behind
it scale with the pixel count, so the window's size matters as much as its
frame rate: 1230x700 is 861k pixels, three quarters of that is 484k, and half
is 215k — a quarter of the work.

The layout is proportional, so a smaller window is the same panel at a
smaller size, not a cropped one. A Pi build opens at 0.75; `AETHER_UI_SCALE`
overrides, between 0.5 (the plugin's minimum size) and 2.0:

```bash
DISPLAY=:1 AETHER_UI_SCALE=0.5 AETHER_UI_FPS=10 jalv.gtk3 http://github.com/Dougal-s/Aether
```

You do not have to rebuild to try this: the window is resizable down to
615x350 with its aspect ratio locked, so dragging its corner in the VNC
viewer has the same effect immediately. Do that first to find a size you can
live with, then make it the default.

Lowering the VNC display's own resolution cuts the encoding side too, and
applies to everything on that display rather than just this plugin.

Why the frame rate is the lever worth pulling: every frame re-runs
`UITree::calculate_layout()` over the whole tree, re-parsing the style
strings, then repaints the window, and VNC then re-encodes the result. All
three scale with the frame rate and nothing else, so halving it halves all of
them. On a Pi 15–20 fps is perfectly watchable for a spectrum analyser.

Two smaller changes go with it. A Pi build (`GUI_GL31`) no longer asks for
framebuffer MSAA: NanoVG antialiases its own geometry, so the samples
largely duplicated that at a cost in fill rate and bandwidth. And the GUI
only asks for a frame when something has actually changed — a parameter, new
peak or sample data, or a resize. That last one helps less than it sounds,
because the DSP sends notify data on every cycle while the UI is open, so in
practice something has nearly always changed; it earns its keep only when the
plugin goes quiet.

None of this is measured — there is no Pi in the loop where these were
written. Compare for yourself:

```bash
AETHER_UI_FPS=60 ./tools/zyn_native_gui.sh on   # then watch top
```

#### Registering the plugin on the Zynthian

Copying the bundle is not enough. Zynthian keeps an engines database
(`engine_config.json`), and:

* a plugin missing from it does not exist as far as the UI is concerned, so it
  cannot be added to a chain and never shows up as a JACK client in QjackCtl;
* a newly scanned plugin is added **disabled**, so it still does not appear in
  the engine list until it is enabled;
* that database also records whether the plugin has a native UI, by looking for
  `X11UI` in its TTL.

`--zyn-enable` does all three in one go, and the UI reloads the file by itself,
so nothing is restarted:

```bash
JOBS=4 ./build-lv2-pi.sh --zynthian --zyn-enable
```

Equivalently, on the device:

```bash
/zynthian/zynthian-sys/sbin/zynengine_tool.py -r ENABLE http://github.com/Dougal-s/Aether
/zynthian/zynthian-sys/sbin/zynengine_tool.py INFO | grep -i aether
```

#### The two parameter views

Zynthian shows plugin parameters in two places, and they come from different
things:

| View | Drawn by | Needs |
| ---- | -------- | ----- |
| The device display | zynthian-ui, from the LV2 port list | nothing extra |
| The VNC display | the plugin's own X11 GUI, hosted by `jalv.gtk3` | the VNC server running, and the engines DB recording the plugin's UI |

zynthian picks `jalv.gtk3` over headless `jalv` only when the `vncserver1`
service is active **and** the engines DB has a UI recorded for the plugin. If
the bundle was first scanned without the X11 UI declared, that field stays
empty and the GUI never appears on VNC however many times the bundle is
recopied — re-running `--zyn-enable` after a full build fixes it.

Deploying uses `rsync` over ssh key auth and needs no git checkout on the
target device. Defaults, overridable in the environment:

| Variable | Default |
| -------- | ------- |
| `PISTOMP_HOST` | `pistomp@pistomp.local` |
| `PISTOMP_LV2` | `/home/pistomp/.lv2` |
| `ZYNTHIAN_HOST` | `root@zynthian.local` |
| `ZYNTHIAN_LV2` | `/usr/lib/lv2` |
| `ZYNTHIAN_BUILD_GUI` | same as `BUILD_GUI` (the Zynthian gets the X11 GUI too) |

```bash
JOBS=4 ZYNTHIAN_LV2=/usr/local/lib/lv2 ./build-lv2-pi.sh --zynthian
```

Copying the bundle is not enough on either device, because both cache what
they know about a plugin:

```bash
JOBS=4 ./build-lv2-pi.sh --pistomp --pistomp-reload   # restarts mod-ui
JOBS=4 ./build-lv2-pi.sh --zynthian --zyn-enable      # rebuilds the engines DB
```

mod-ui caches plugin info, the preset list included, so a bundle that gains
presets keeps showing the old list until the service restarts.
`PISTOMP_RELOAD_CMD` overrides the restart command if the service is named
something else on your image.

Other useful variables:

```bash
JOBS=4 PREFIX=/usr/local ./build-lv2-pi.sh    # system-wide local install
JOBS=4 BUILD_GUI=OFF ./build-lv2-pi.sh        # MOD GUI only, no X11 GUI or GL deps
JOBS=4 BUILD_TYPE=Debug ./build-lv2-pi.sh
```

The X11 GUI needs the GL and X11 headers:

```bash
sudo apt install build-essential cmake libx11-dev libgl-dev libglx-dev
```

Run `./build-lv2-pi.sh --help` for the full list.

#### OpenGL on the Raspberry Pi

The stock GUI build targets OpenGL 3.3: NanoVG's GL3 backend compiles its
shaders as GLSL 1.50 and Aether's own shaders declare `#version 330 core`. The
Pi's V3D driver stops at OpenGL 3.1 / GLSL 1.40, so on a Pi the window never
opens and jalv reports:

```
0:1(10): error: GLSL 1.50 is not supported. Supported versions are: 1.10, 1.20, 1.30, 1.40, 1.00 ES, and 3.00 ES
failed to create a NanoVG context
```

`GUI_GL31=ON` targets GLSL 1.40 instead, which V3D accepts. It lowers Aether's
three shaders to `#version 140`, binds the vertex attributes by name at link
time (`layout(location = ...)` needs 3.30), and compiles NanoVG's GL3 backend
against a copy of `nanovg_gl.h` with its one `#version 150 core` line changed
— the submodule itself is untouched, and the build fails loudly if upstream
ever changes that line. Nothing in either set of shaders needs more than 1.40.

`build-lv2-pi.sh` turns it on by default, since it only ever targets Pis. This
affects the native GUI on the dev Pi and on the Zynthian's VNC display alike:

```bash
JOBS=4 GUI_GL31=OFF ./build-lv2-pi.sh    # stock OpenGL 3.3 build
```

### Additional Options

| Option      | Description | Values   |
| ----------- | ----------- | -------- |
| BUILD_GUI | Build the native X11/Cocoa/Windows gui, and declare it in `aether.ttl`. With `off` the bundle contains no `ui:ui` and no UI description, so hosts see a plugin with no native UI. | `on` / `off` |
| GUI_GL31 | Target OpenGL 3.1 / GLSL 1.40 in the GUI instead of 3.3. Required on the Raspberry Pi's V3D driver, where the default build cannot create a NanoVG context. `build-lv2-pi.sh` defaults it to `on`. | `on` / `off` |
| BUILD_PRESETS | Install the ten factory presets into the bundle. Defaults to `on`. | `on` / `off` |
| BUILD_MODGUI | Install the MOD web GUI (`modgui.ttl` and the `modgui` directory) into the bundle. Defaults to `on`. | `on` / `off` |
| BUILD_TESTS | Build unit tests. The tests can be run using `make test` and individual tests can be found in `builds/tests/tests`. | `on` / `off` |
| BUILD_BENCHMARKS | Build benchmarks. The benchmarks can be run using `make test` and individual benchmarks can be found in `builds/tests/benchmarks`. | `on` / `off` |
| CMAKE_BUILD_TYPE | Debug adds runtime checks and debug information. Release enables additional optimizations. Can also be set using the `--config` flag when running cmake.  | `debug` / `release` |
| FORCE_DISABLE_DENORMALS | Disables denormal floating point numbers at the beginning of every processing block. This is usually redundant as the plugin host should already do this. Defaults to `on`. | `on` / `off` |

### Installing

The build process will create an lv2 plugin bundle called `aether.lv2` in the build directory, which can be copied to the appropriate [platform specific location](https://lv2plug.in/pages/filesystem-hierarchy-standard.html)(`~/.lv2`, `$HOME/Library/Audio/Plug-Ins/LV2`, `%APPDATA%/LV2`), where it can be picked up by an lv2 plugin host.

For mod-host / mod-ui / pi-Stomp, put the bundle somewhere on the host's
`LV2_PATH` (commonly `/usr/local/lib/lv2` or `~/.lv2`) and rescan the plugins,
or just run `JOBS=4 PREFIX=/usr/local ./build-lv2-pi.sh`.
