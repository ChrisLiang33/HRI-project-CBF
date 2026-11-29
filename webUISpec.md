# Spec: Web UI for the Reachy Mini AR maze

## Context

This project uses a Reachy Mini to look down at a table through its head camera. It overlays a
randomly generated maze on the live video. Each maze cell is sized as a multiple of a Sphero BOLT's
diameter (73 mm). Today everything runs in an OpenCV window (`test.py`). Prompts and results only
appear as `print()` lines in the terminal, and keys only work when the OpenCV window has focus.

Read `README.md` first for the full project, then `test.py` for the current logic.

**The task:** build a browser-based UI that replaces the OpenCV window. It should run standalone
with a simulated backend and come with tests, so it can be connected to the real Reachy and to
`test.py` logic later. This covers the first two items in the README's "Next steps":

- On-screen prompts for calibration ("click the center", "click the edge") and a recalibrate button
- Move the video, prompts, clicks and controls into a web page (stream from a small server) instead of an OpenCV window

Everything else in "Next steps" (sphero tracking, heading calibration, solving and driving) is
**out of scope**. Leave it out of the code.

## Goals

1. **Console mirror and prompts.** Everything the program would print to the terminal also
   appears in the page: in a log panel, and as a prominent prompt banner for the current step.
   Examples: "Click the center of the sphero", `pitch = 28`,
   `sphero diameter = 64px -> 11x6 maze, cell 160px`.
2. **Video with the maze overlay.** A live (or simulated) camera stream with the maze drawn on
   top. Clicks on the video calibrate the sphero size.
3. **Maze mini-map.** A small top-down schematic of the current maze grid, separate from the
   video, that stays readable even when the video is dark or noisy.
4. **Reachy head widget.** A small drawn Reachy Mini head in a corner of the page. It moves in the
   direction of the controls. Tilting the camera down nods the head down, tilting up raises it.
   The widget shows the current pitch in degrees.
5. **Controls.** On-screen buttons plus keyboard shortcuts that match the existing keys.
6. **Tests.** Automated tests that run with no Reachy, no camera and no Bluetooth.
7. **Easy to integrate later.** Hardware access sits behind small interfaces, so the real camera
   and head can be plugged in without changing the UI.

## Non-goals (do not build)

- Sphero BLE connection, sphero tracking, heading calibration, maze solving or driving
- ArUco anchored mode (`ANCHOR = True`) and auto circle detection (`AUTO_DETECT = True`)
- Changes to existing files (`test.py`, `camera_view.py`, `reachy_setup.py`, `sphero_diag.py`,
  `start_daemon.sh`). Copy or extract logic into the new package instead. If a small refactor of
  `test.py` would clearly help later integration, describe it in the final summary instead of
  doing it.
- Login, multi-user support, deployment, a frontend build step, or CDN assets (the lab may be
  offline)

## Constraints

- Python 3.14, macOS (Apple Silicon). Use the existing `reachy-env` virtual environment.
- Existing deps: `reachy_mini` 1.12.0, `opencv-python`, `numpy`. For the server, use FastAPI +
  uvicorn. Check `pip show fastapi uvicorn` first, since `reachy_mini` may already pull them in.
  Only add what is missing, and list it in a new `webui/requirements.txt`.
- The Reachy daemon already uses **port 8000**. The UI server must use a different port; default
  to **8765**, configurable with `--port`.
- Frontend: plain HTML, CSS and JavaScript (ES modules), with no framework and no build step. Use
  SVG or canvas for drawing.
- `webui` must not import `reachy_mini` at module import time. Import it lazily, only inside the
  real adapter, so tests and fake mode run without it.
- If `import pyexpat` fails (see README Troubleshooting), run commands with
  `DYLD_LIBRARY_PATH=/opt/homebrew/opt/expat/lib reachy-env/bin/python ...`.

## Proposed layout

```
webui/
  __init__.py
  __main__.py        # python -m webui [--backend fake|reachy] [--port 8765]
  config.py          # defaults copied from test.py: PITCH, HEAD_X_MM, CELL_IN_SPHEROS, limits
  maze.py            # pure: maze sizing + random maze generation (seedable)
  state.py           # AppState + calibration state machine + command handling (pure, no I/O)
  log.py             # log bus: prints to console AND broadcasts to connected pages
  backends.py        # FrameSource / HeadDriver protocols, Fake* and Reachy* implementations
  server.py          # FastAPI app: static files, MJPEG stream, WebSocket
  static/
    index.html
    style.css
    app.js           # wiring: WebSocket, keyboard, buttons, clicks
    overlay.js       # draws maze over the video (pure helpers exported for tests)
    minimap.js       # top-down maze schematic
    head.js          # Reachy head widget (pure pose -> transform helpers exported)
    coords.js        # display <-> frame coordinate mapping (pure)
tests/
  test_maze.py
  test_state.py
  test_log.py
  test_server.py
  js/
    head.test.mjs
    coords.test.mjs
    overlay.test.mjs
```

The names are a suggestion. Keep the split between pure logic (`maze.py`, `state.py`, the pure JS
helpers) and I/O (`server.py`, `backends.py`, DOM code), because that split is what makes the
tests possible.

## Behaviour

### Maze sizing (must match `test.py`)

The README describes the rule. Check it against the actual code in `test.py` and copy that code
if the two differ:

- `d` = sphero diameter in pixels = 2 × distance between the center click and the edge click
- `cell = round(CELL_IN_SPHEROS * d)` pixels
- `cols = floor(0.9 * frame_width / cell)`, `rows = floor(0.9 * frame_height / cell)`, each
  clamped to 3–30
- The maze is centered in the frame and fixed in image coordinates, so tilting the head does not
  move it
- `CELL_IN_SPHEROS` (`k`) is adjustable with `=` / `-` within 1.5–4. Use the same step size as
  `test.py`. Default: the `test.py` value (2.5). The study uses 1.5; make that a config value,
  not a hard-coded change.
- Maze generation: a perfect maze (one route between any two cells, every cell reachable), with an
  optional seed for tests. If `test.py` has a generator, use the same algorithm.

### Calibration state machine

States: `WAIT_CENTER` → `WAIT_EDGE` → `CALIBRATED`.

| State | Banner prompt | Click on video does |
|---|---|---|
| `WAIT_CENTER` | "Click the **center** of the sphero" | Stores the center, moves to `WAIT_EDGE` |
| `WAIT_EDGE` | "Now click a point on its **edge**" | Computes `d`, sizes and generates the maze, moves to `CALIBRATED` |
| `CALIBRATED` | "Calibrated: d = 64 px → 11 × 6 maze, cell 160 px" | Nothing (use Recalibrate) |

- **Recalibrate** (button or `c`) clears the maze and returns to `WAIT_CENTER`
- An edge click that gives a radius under 3 px is rejected with a prompt to try again (stays in
  `WAIT_EDGE`)
- Clicks outside the frame are ignored
- Show the center click as a marker on the video while waiting for the edge click

### Controls

The keys match `test.py`. They work anywhere on the page except when a text field has focus, and
each key also has a button.

| Key | Button | Action |
|---|---|---|
| `w` / `s` | ▲ Tilt up / ▼ Tilt down | Pitch −2° / +2°, clamped to ±35° (positive = camera down) |
| `=` / `-` | Bigger / Smaller cells | Change `k` within 1.5–4. If calibrated, resize and regenerate the maze |
| `n` | New maze | New random maze, same size (only when calibrated) |
| `c` | Recalibrate | Back to `WAIT_CENTER` |
| `p` | Screenshot | Save the frame with the maze drawn on it to `screenshots/maze_<date>_<time>.png`, with no UI chrome or status text. Render it on the server with OpenCV so it matches the current figures |
| `f` | Save frame | Save the raw frame to `snapshot.png` |
| `q` | — | Not bound in the browser. Stop the server with Ctrl+C in the terminal |

Show a one-line warning in the log when a pitch change hits the ±35° limit. After a tilt, show a
reminder that the calibration may now be off ("Pitch changed — press c to recalibrate"), since
the sphero's pixel size depends on pitch. This matches the README.

### Console mirror (log bus)

- Every message goes through one function, e.g. `log.emit(text, level="info"|"warn"|"error"|"prompt")`.
  It **prints to the terminal exactly as `test.py` does today** and broadcasts to all connected
  pages.
- Keep the existing strings so the terminal output stays familiar and can be grepped:
  `pitch = N` and `sphero diameter = Npx -> CxR maze, cell Mpx`.
- The page shows a scrolling log panel (newest at the bottom, monospace, timestamps, last 200
  lines) and a banner for the current prompt.
- When a page connects, it receives the recent history, so a page opened late still shows what
  happened.

### Video and maze overlay

- `GET /video.mjpg` serves a multipart MJPEG stream of raw camera frames (JPEG via `cv2.imencode`)
  at about 15–30 fps. It is shown in an `<img>` tag.
- The maze is drawn **on the client**, on a canvas layered exactly over the `<img>`, from maze
  data in the state message (frame size, origin, cell px, cols, rows, walls). Use green lines like
  the current overlay. This keeps the video stream simple and makes overlay drawing testable.
- Clicks on the video are converted from displayed pixels to frame pixels in `coords.js`. This
  must account for the `<img>` being scaled and letterboxed (`object-fit: contain`).
- The video area keeps the frame's aspect ratio (16:9 for 1920×1080) and fills the available
  width.

### Maze mini-map

- A small panel (about 240 px wide) that draws the current maze grid top-down from the same maze
  data: dark walls on a light background, with `C × R`, cell px and `k` written underneath
- Before calibration it shows a placeholder: "No maze yet — calibrate first"
- It does not need perspective correction. It is a schematic of the grid, not a ground-plane map.

### Reachy head widget

- An SVG drawing of a Reachy Mini head (rounded head, two camera "eyes", two antennas), about
  140 px, fixed in a corner of the page (bottom right by default), drawn from simple shapes. It
  shows the head **in profile** so pitch is visible as a nod.
- The pose comes from the **server's state** (the pitch actually sent to the head), not from the
  key press directly, so the widget shows what the robot was told.
- Positive pitch (camera down) rotates the head forward and down; negative rotates it up. Use the
  real angle (1° on the robot = 1° in the drawing), clamped to ±35°.
- Animate smoothly to the new pose (CSS transition of about 200 ms).
- When a tilt control is pressed, briefly flash a small arrow (▲/▼) next to the head in the
  direction of motion. Show the arrow in a warning color if the limit was hit.
- Show the pitch underneath ("pitch 28°") and the backend name ("fake" / "reachy").
- Write the pose → transform logic as a pure function (e.g. `headTransform({pitch, yaw})`) that
  takes `yaw` and ignores it for now, so head turning can be added later without changing the
  interface.

### WebSocket protocol (`/ws`)

All messages are JSON. Client → server:

```json
{"type": "click", "x": 812.0, "y": 455.5}          // frame pixel coordinates
{"type": "command", "name": "tilt_up"}              // tilt_up, tilt_down, cell_bigger, cell_smaller,
                                                    // new_maze, recalibrate, screenshot, save_frame
```

Server → client:

```json
{"type": "state", "state": {
  "backend": "fake",
  "frame": {"width": 1920, "height": 1080},
  "pitch": 26, "pitch_limit": 35,
  "calibration": {"phase": "WAIT_EDGE", "center": [960, 540], "diameter_px": null},
  "k": 2.5,
  "maze": null | {"cols": 11, "rows": 6, "cell_px": 160, "origin": [x, y],
                  "walls": {"h": [[...]], "v": [[...]]}},
  "prompt": "Now click a point on its edge"
}}
{"type": "log", "time": "19:13:02", "level": "info", "text": "pitch = 28"}
{"type": "event", "name": "limit_hit", "direction": "down"}   // optional, drives the arrow flash
```

Send the full state after every change. It is small, and this avoids sync bugs. Keyboard keys are
mapped to commands on the client, so the server never deals with key codes. Pick the wall
representation and document it in `maze.py`. The tests must assert on it.

### Backends

```python
class FrameSource(Protocol):
    def size(self) -> tuple[int, int]: ...          # (width, height)
    def get_frame(self) -> np.ndarray: ...           # BGR uint8, H x W x 3

class HeadDriver(Protocol):
    def set_pitch(self, degrees: float) -> None: ...
    def get_pitch(self) -> float: ...
```

- **`FakeFrameSource`**: a synthetic 1920×1080 "table" image (light gray with mild noise), a
  darker circle about 60 px across standing in for the sphero, and a frame counter or timestamp
  in a corner so it is visibly live. Optionally it shifts slightly with pitch so tilting
  visibly does something.
- **`FakeHeadDriver`**: stores the pitch and records every call (for tests)
- **`ReachyFrameSource` / `ReachyHeadDriver`**: thin adapters that copy **exactly** how `test.py`
  gets frames (`media.get_frame()`, copying the read-only array) and sets head pitch (including
  `HEAD_X_MM`). Do not invent SDK calls; if something in `test.py` is unclear, leave a `TODO` and
  mention it in the summary. Call `reachy_setup.py`'s exposure helper at startup like `test.py`
  does, and warn and carry on if it fails. These adapters are tested by hand only.
- Choose the backend with `--backend fake|reachy` (default `fake`). With `reachy`, if the daemon
  is not reachable (`http://localhost:8000/api/daemon/status`), print a clear error telling the
  user to run `./start_daemon.sh`, then exit.

## Tests

Use `pytest` for Python. For JavaScript, use Node's built-in runner (`node --test tests/js`) with
no npm dependencies. All tests must pass with no hardware attached.

**`test_maze.py`**
- Sizing: for a 1920×1080 frame with given `d` and `k`, the expected `cell`, `cols` and `rows`.
  Include a case that clamps to 3 and one that clamps to 30
- `k` stays within 1.5–4 at both ends
- The generated maze is perfect: every cell is reachable from (0,0) (BFS), and the number of
  open internal passages = `cols*rows - 1`
- The same seed gives the same maze; different seeds usually give different mazes
- The maze is centered: origin = `(frame - grid)/2` (within rounding)

**`test_state.py`**
- Center click → `WAIT_EDGE`; edge click 32 px away → `CALIBRATED` with `diameter_px == 64` and a
  maze
- A tiny radius is rejected; clicks outside the frame are ignored; clicks in `CALIBRATED` do
  nothing
- `recalibrate` returns to `WAIT_CENTER` and clears the maze
- `tilt_up`/`tilt_down` change pitch by ∓2/±2, clamp at ±35, call `FakeHeadDriver.set_pitch`, and
  emit `pitch = N`
- `cell_bigger`/`cell_smaller` resize an existing maze; `new_maze` keeps the size and changes
  the walls (seeded)
- `new_maze` before calibration does nothing and logs a hint

**`test_log.py`**
- `emit` prints to stdout (use `capsys`) and delivers to subscribers
- The calibration message matches `sphero diameter = 64px -> 11x6 maze, cell 160px` exactly
  (use the real numbers your sizing gives)
- History is capped and replayed to new subscribers

**`test_server.py`** (FastAPI `TestClient`, fake backend)
- `GET /` returns 200 HTML that references `app.js`
- `/ws`: on connect, the client receives the state, then recent log history; a sent click changes
  the phase; a sent `tilt_down` returns state with pitch +2
- `GET /video.mjpg`: content type `multipart/x-mixed-replace`; the first part starts with JPEG
  bytes `FF D8`. Read one chunk and close, without hanging
- `screenshot` and `save_frame` write PNGs (redirect output dirs to `tmp_path`)

**JS tests**
- `coords.test.mjs`: display → frame mapping for exact fit, letterboxed and pillarboxed layouts,
  and a click on the letterbox bars returns `null`
- `head.test.mjs`: pitch 0 → neutral; +20 → rotated forward/down by 20°; values past ±35 are
  clamped; yaw is accepted and ignored
- `overlay.test.mjs`: turning the maze data into line segments gives the expected count for a
  small known maze (e.g. 3×3 with a fixed wall set)

Add a short `tests/README.md` or a section in the main README with the commands:

```bash
source reachy-env/bin/activate
pytest -q
node --test tests/js
```

## Running

```bash
# simulated, no hardware
python -m webui
# open http://localhost:8765

# real robot (daemon must be running in another tab: ./start_daemon.sh)
python -m webui --backend reachy
```

## Acceptance criteria

1. `python -m webui` starts on port 8765 with no Reachy attached. The page shows a live
   simulated video, a prompt banner, a log panel, the mini-map placeholder, controls and the head
   widget.
2. Clicking the fake sphero's center and then its edge produces a maze over the video and in the
   mini-map. The banner and the terminal both show the `sphero diameter = ...` line.
3. `w`/`s` (and the buttons) change the pitch shown in the head widget, which nods the right way
   (down for `s`). The terminal prints `pitch = N`. The limit at ±35 is enforced and flagged.
4. `=`, `-`, `n`, `c`, `p` and `f` behave as in the table above.
5. Resizing the browser window keeps the overlay aligned with the video, and clicks still map to
   the right frame pixels.
6. `pytest -q` and `node --test tests/js` pass, with no network and no hardware.
7. No existing project file is modified (except adding the run and test commands to the README, if
   wanted).

## Suggested order of work

1. `maze.py` and `state.py` with their tests (pure logic first)
2. `log.py` and the fake backends
3. `server.py` (WebSocket and MJPEG) with server tests
4. Static page: video, overlay, clicks and coordinate mapping, with JS tests
5. Prompt banner, log panel, controls, keyboard
6. Mini-map and head widget
7. The `reachy` backend adapters (copy from `test.py`), tested by hand
8. Final summary: what was built, how to run it, any `TODO`s in the real adapters, and suggested
   `test.py` refactors for later integration

## Design notes

Keep the look clean and readable on a laptop screen in a lab. Use a dark UI around the video, so
the camera image and green maze lines stand out. Make the prompt banner large and high-contrast,
since it is what a participant or experimenter reads first. Put the head widget and mini-map in
fixed places that do not cover the maze.