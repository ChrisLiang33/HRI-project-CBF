# Maze Research: Reachy Mini AR maze for a Sphero BOLT

A Reachy Mini looks down at a table through its head camera and overlays a randomly generated
maze on the live video. The maze is sized from the diameter of a Sphero BOLT, so each cell is a
fixed multiple of the sphero's width. The sphero is controlled over Bluetooth LE.

> Status: the AR maze overlay works. Sphero connection is working; driving the sphero through
> the maze using camera tracking is not built yet.

## Hardware

- Reachy Mini (Lite, connected over USB) with its built-in camera
- Sphero BOLT (advertises as `SB-XXXX`; this project's is `SB-C4A8`)
- macOS (developed on Apple Silicon)
- A smooth, hard, light-colored surface for the maze. **Carpet does not work**: the BOLT will not
  roll on it, and the green maze lines are harder to see.

## Files

| File | What it does |
|---|---|
| `test.py` | Main program: live camera view, click-to-calibrate sphero size, AR maze overlay, head tilt controls |
| `camera_view.py` | Plain camera viewer with noise reduction and gamma correction |
| `hello_reach.py` | Smoke test: tilts the head, raises the antennas, returns to neutral |
| `reachy_setup.py` | Turns on the camera's auto-exposure priority using `uvc-util` |
| `start_daemon.sh` | Starts the Reachy daemon with the expat library fix |
| `sphero_diag.py` | Connects to the BOLT, then rolls at increasing speeds, each with its own LED color |
| `marker_0.png`, `marker_1.png`, `marker_2.png` | ArUco markers (DICT_4X4_50) for anchored mode |
| `reachy-env/` | Python virtual environment (recreate it with the steps below) |

## Setup

### 1. Python environment

The project used Python 3.14 with a virtual environment named `reachy-env`.

```bash
python3 -m venv reachy-env
source reachy-env/bin/activate
pip install reachy-mini opencv-python numpy spherov2 bleak
```

Versions used: `reachy_mini` 1.12.0, `opencv-python` 5.0.0.93, `numpy` 2.5.4, `spherov2` 0.12.1,
`bleak` 3.0.2.

### 2. Camera exposure helper (`uvc-util`)

`reachy_setup.py` calls [`uvc-util`](https://github.com/jtfrey/uvc-util) to enable
auto-exposure priority. `test.py` calls it at startup.

```bash
git clone https://github.com/jtfrey/uvc-util.git
cd uvc-util/src
gcc -o uvc-util -framework IOKit -framework Foundation uvc-util.m UVCController.m UVCType.m UVCValue.m
./uvc-util --list-devices        # should list "Reachy Mini Camera"
```

Then edit `UVC_UTIL` at the top of `reachy_setup.py` to point at your built binary. The path in
the file is specific to this machine. If `uvc-util` is missing, the script prints a warning
and carries on, but the image may be darker or noisier.

### 3. Permissions (macOS)

- **Camera:** allow your terminal app when macOS asks.
- **Bluetooth:** System Settings → Privacy & Security → Bluetooth → enable your terminal app.
  Without it, the sphero scan finds nothing or fails.

## Physical setup and camera angle

The maze is drawn over the live video, so the camera view is the only "maze". Get the view right
before calibrating anything.

### Layout

1. Put the play surface (smooth, hard, light-colored, no carpet) on the desk in front of the Reachy.
2. Place the Reachy Mini at the edge of the surface, facing it, with its base flat and not touching
   the surface. Keep clear space in front of the head: the head must not touch the front section when it
   tilts.
3. Put the Sphero BOLT on the surface in front of the Reachy, inside the area the camera sees, with
   at least a few sphero diameters of free space around it. Evenly lit, no glare on the surface.
4. Leave the Reachy plugged in and **do not move it, the surface, or the camera angle after
   calibrating**. The maze is fixed in image coordinates and the sphero's pixel size depends on the
   geometry. Moving anything means re-clicking the sphero (`c`).

### Angling the camera

1. Start the daemon: `./start_daemon.sh` (leave it running).
2. In another tab: `source reachy-env/bin/activate && python test.py`. The head tilts to `PITCH`
   (the code default is 26°; 26-27° was used). **Positive pitch tilts the camera down.**
3. Click the video window so it has keyboard focus. Keys do nothing in the terminal.
4. Tilt with `w` (up) and `s` (down), 2° per tap. The terminal prints `pitch = N`. Stop when the
   whole play area and the sphero are in view, with the sphero near the middle of the frame.
5. Do not go beyond about ±35°. `HEAD_X_MM = -3` (head shifted 3 mm back) is the tested setting and
   keeps the head clear of the front section. If the head still droops, sags or presses into it,
   lower `PITCH` and restart; a much larger offset made the droop worse.
6. Write the final pitch back into `PITCH` at the top of `test.py` so the next run starts there.
7. Calibrate: click the **center** of the sphero, then a point on its **edge**. The terminal prints
   `sphero diameter = Npx -> CxR maze, cell Mpx`. Record these numbers (see below).

To check the actual frame size, run once with the daemon up:
`python -c "from reachy_mini import ReachyMini; m=ReachyMini(); import time; time.sleep(1); print(m.media.get_frame().shape)"`
The Lite camera's default mode is 1920x1080 at 60 fps. The SDK also lists larger modes. Confirm
which one you actually received before writing it in the paper.

### Measurements to record

**These measurements are annotation only, for the screenshots and figures.** Nothing in the software uses them: the maze scale comes from the sphero's pixel diameter, so a change in height or distance is handled by calibrating again. The first values below were taken over carpet. The BOLT does not roll well on carpet, so the study runs on bare floor. Update the annotations to match that setup, and click the sphero again (`c`) there, because the sphero's size in the image changes. Use a tape measure and write the units.

| Quantity | How to measure | Value |
|---|---|---|
| Camera height above the surface | Vertical distance from the camera lens to the surface, with the head at the final pitch | about 61 cm (2 ft) |
| Final head pitch | The `pitch = N` last printed (also `PITCH`) | _____ ° |
| `HEAD_X_MM` | Value in `test.py` (`-3` used) | -3 mm |
| Reachy base to the near edge of the visible area | Horizontal distance along the surface from the front of the base to the closest visible surface point | _____ cm |
| Reachy base to the far edge of the visible area | Same, to the farthest visible point | _____ cm |
| Reachy's table to the sphero | Horizontal distance from the edge of the table the Reachy sits on to the sphero's center (measured to the table, not the base) | about 107 cm (3.5 ft) |
| Surface size and material | Tape measure; note the material | _____ x _____ cm, _____ |
| Camera lens to sphero (straight line) | Tape measure from the lens to the sphero's center | about 122 cm (4 ft); matches the height and horizontal distance (about 123 cm) |
| Frame size | `frame.shape` (height, width). This is the camera mode, so it does not change between setups | 1920 x 1080 px (inferred; confirm with `frame.shape`) |
| Sphero diameter in the image `d` | Printed after each calibration. Changes with distance and pitch, so it is not a fixed property of the setup | varies |
| Maze grid `C x R` and cell width in pixels | Printed after each calibration. Changes with distance, unless the grid size is fixed | varies |
| `CELL_IN_SPHEROS` (`k`) | Value in `test.py`, or the `=` / `-` keys (1.5-4). The code default is 2.5; the paper says 1.5 | 1.5 for the study |

The BOLT is 73 mm in diameter, so the image scale at the sphero is `73 mm / d` mm per pixel. The
maze is an overlay, so its physical size on the surface is approximate:

- cell width ≈ `k x 73` mm (for `k = 1.5`, about 110 mm)
- maze width ≈ `C x k x 73` mm and maze height ≈ `R x k x 73` mm

Because the camera looks down at an angle, the scale is not the same everywhere in the image: the
far side of the surface is compressed. These numbers are exact only near the sphero. If you need a
true ground-plane size, measure the visible area with the tape measure instead.

## Running

### Start the Reachy daemon

In its own terminal tab, leave it running:

```bash
./start_daemon.sh
```

This wraps `reachy-mini-daemon` with a library fix (see the pyexpat entry under Troubleshooting).
One-time setup for it: `brew install expat`. If your Python is not affected, plain
`source reachy-env/bin/activate && reachy-mini-daemon` also works.

Check it is up: `curl http://localhost:8000/api/daemon/status` should show `"state":"running"`.

### AR maze

```bash
python test.py
```

1. The head tilts to `PITCH` (default 26-27°). Click the **video window** to focus it.
   Keys only work in that window, not in the terminal.
2. Click the **center** of the sphero, then click its **edge**. The distance between the two
   clicks gives its radius.
3. A maze appears. Each cell is `CELL_IN_SPHEROS` (2.5) sphero diameters wide, and the grid is
   sized to fill about 90% of the frame.

| Key | Action |
|---|---|
| `w` / `s` | Tilt head up / down (2° per press) |
| `=` / `-` | Larger / smaller cells (1.5-4x the sphero diameter) |
| `n` | New random maze, same size |
| `c` | Throw away the calibration and click the sphero again |
| `p` | Screenshot of the view with the maze overlaid, saved to `screenshots/maze_<date>_<time>.png` (no status text; for figures) |
| `f` | Save the raw camera frame to `snapshot.png` |
| `q` | Quit |

Settings at the top of `test.py`:

| Setting | Meaning |
|---|---|
| `PITCH` | Starting head tilt in degrees. Positive tilts the camera down |
| `HEAD_X_MM` | Shifts the head forward/back in mm (negative = back). `-3` works well (the head clears the front section). Larger shifts pressed the head into the front body and caused it to droop |
| `CELL_IN_SPHEROS` | Cell width as a multiple of the sphero's diameter |
| `AUTO_DETECT` | `False` = click to calibrate (default, reliable). `True` = try circle detection |
| `ANCHOR` | `False` = maze fixed on screen. `True` = maze attached to ArUco marker 0 (print `marker_0.png`) |

### Sphero BOLT

Wake the sphero (tap it or take it off the charger), close the Sphero Edu / Play app on your phone,
put it on a smooth hard surface with clear space, then:

```bash
python sphero_diag.py
```

It connects (retrying up to 4 times), prints the battery if readable, then rolls for 1 second at
each speed. The LED color tells you which speed is running:

| Speed | Color |
|---|---|
| 60 | magenta |
| 100 | blue |
| 140 | cyan |
| 180 | yellow |
| 220 | red |

White means paused. Note the first color at which it actually moves; that is the minimum
usable speed on your surface.

Minimal example:

```python
from spherov2 import scanner
from spherov2.sphero_edu import SpheroEduAPI
from spherov2.types import Color

toy = scanner.find_toy(toy_name="SB-C4A8")
with SpheroEduAPI(toy) as droid:
    droid.set_main_led(Color(0, 255, 0))
    droid.roll(0, 100, 1)        # heading 0, speed 100, 1 second
```

Heading 0 is whatever direction the sphero faced when it connected, not "up" in the camera
image. Mapping sphero headings to camera directions will need a calibration step.

## Troubleshooting

**`w`/`s` keys do nothing.** Click the video window first. Keys typed in the terminal are ignored.

**Head droops or sags when tilting.** Keep `HEAD_X_MM = -3`, lower `PITCH` (try 22-24) and restart the daemon. The head
was likely pressing against the front section. The daemon status endpoint
(`/api/daemon/status`) shows whether motors are still enabled and any control-loop errors.

**`cv2.error ... NumPy array marked as readonly`.** `get_frame()` returns a read-only array. Draw
on a copy (`test.py` already does this).

**Sphero does not move.** Use a hard smooth surface (not carpet), raise the speed (the BOLT
often needs more than 40-60), and charge it fully. The LEDs working only proves Bluetooth is
connected, not that the battery can drive the motors.

**`BleakCharacteristicNotFoundError: Characteristic 00010002-... was not found`.** Intermittent
macOS Bluetooth service-discovery failure. `sphero_diag.py` retries automatically. If it keeps
failing: put the BOLT on its charger briefly to reset it, toggle Mac Bluetooth off and on, and make
sure no phone app is connected.

**`couldn't read battery: IndexError`.** The BOLT returned an empty reply to the battery query.
Harmless; rolling is unaffected.

**`ImportError ... pyexpat ... Symbol not found: _XML_SetAllocTrackerActivationThreshold`.**
Seen with Homebrew Python 3.14.10 on macOS 26.2: `import pyexpat` fails because the system
`/usr/lib/libexpat.1.dylib` is older than the one this Python build expects. Anything that imports
`xml` breaks, including `pip` and `reachy-mini-daemon`. Fix: `brew install expat`, then start the
daemon with `./start_daemon.sh`. That script sets `DYLD_LIBRARY_PATH=/opt/homebrew/opt/expat/lib`
and calls Python directly. Setting the variable and then running `reachy-mini-daemon` does **not**
work, because that entry point starts with `#!/bin/sh` and macOS strips `DYLD_*` variables when it
launches a protected shell. For other commands, run
`DYLD_LIBRARY_PATH=/opt/homebrew/opt/expat/lib reachy-env/bin/python ...`.

## How the maze is sized

The sphero's diameter in pixels `d` (from your two clicks) sets the cell size:
`cell = round(CELL_IN_SPHEROS * d)` pixels. Columns and rows are
`floor(0.9 * frame_size / cell)`, clamped to 3-30. The maze is rendered at its final pixel
size and centered in the frame, so it does not move when you tilt the head. Recalibrate with `c` after
moving the camera or changing pitch.

## Next steps (not built yet)

- On-screen prompts for calibration ("click the center", "click the edge") and a recalibrate button
- Move the video, prompts, clicks and controls into a web page (stream from a small server) instead of an OpenCV window
- Track the sphero's position in the video (marker, LED color or manual lock)
- Calibrate sphero heading against the camera axes
- Solve the maze and drive the sphero along the path

## Future ideas (not planned for the current paper)

- **Hidden maze.** Draw the walls only near the sphero, or reveal them as the participant explores,
  so the maze must be discovered. Variants: local reveal (radius of 1-2 cells around the tracked
  sphero), remembered reveal (explored areas stay visible), reveal only on a bump, or fully hidden
  (the audio/haptic/antenna signals are the only wall cues). The overlay is already a wall image
  blended onto the video, so this is a mask on top of it. It needs the run-time sphero tracker.
  It changes the research question from "which warning is preferred" to "which signal best conveys
  the maze". Treat maze visibility as its own factor, with the visible maze as the baseline, and do not
  mix it into the four signal conditions (visible/hidden x 4 signals is 8 conditions).
- **Harder mazes for the visible version.** A larger grid or loops (several routes) increases planning
  time but not driving difficulty. A smaller `k` makes driving harder, but `k` = 1.5 is already tight.

