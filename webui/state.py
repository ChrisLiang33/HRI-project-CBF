"""The guided setup and the maze, with no I/O: the server feeds it clicks and commands.

Steps (phase):
  AIM      point the camera at the floor (tilt the Reachy's head, or move the phone by hand)
  SIZE     enter the size of the rectangle lying on the floor
  CORNERS  click its 4 corners: near-left, near-right, far-right, far-left
  CHECK    the maze is drawn in perspective; put the sphero in a cell to check the scale
  DONE     ready; clicking the video marks where the floor ends (e.g. a wall)
"""
import random

import numpy as np
from floor import FloorPlane          # src/reachy/floor.py

from . import config
from .maze import clamp, clamp_k, generate_maze

PHASES = ("AIM", "SIZE", "CORNERS", "CHECK", "DONE")
CORNER_NAMES = ("near-left", "near-right", "far-right", "far-left")

PROMPT_AIM_HEAD = "Tilt the head until the floor, the Sphero and your rectangle are in view, then click Next"
PROMPT_AIM_HAND = "Point the camera at the floor so the Sphero and your rectangle are in view, then click Next"
PROMPT_SIZE = "Measure the rectangle on the floor and enter its size, then click Next"
PROMPT_BAD_CORNERS = ("Those 4 points don't make the rectangle. Click the corners in order: "
                      "near-left, near-right, far-right, far-left")
PROMPT_NO_FIT = "No maze fits on the visible floor: use smaller cells, or aim the camera lower and recalibrate"
PROMPT_NOT_FLOOR = "That point is above the horizon, so it isn't floor. Click lower"


class AppState:
    def __init__(self, frame_size, head, log, backend="fake", pitch=config.PITCH,
                 k=config.CELL_IN_SPHEROS, seed=None, rect_mm=(config.REF_W_MM, config.REF_D_MM)):
        self.frame_w, self.frame_h = frame_size
        self.head = head                  # None: the camera is aimed by hand
        self.log = log
        self.backend = backend
        self.pitch = clamp(pitch, -config.PITCH_LIMIT, config.PITCH_LIMIT)
        self.k = clamp_k(k)
        self.rng = random.Random(seed)
        self.rect_mm = tuple(float(v) for v in rect_mm)
        self.phase = "AIM"
        self.clicks = []
        self.floor = self.layout = self.maze = self.floor_end_y = None
        self.segments = []
        self.prompt = self.aim_prompt()

    def aim_prompt(self):
        return PROMPT_AIM_HEAD if self.head else PROMPT_AIM_HAND

    def start(self):
        if self.head:
            self.head.set_pitch(self.pitch)
            self.log.emit(f"pitch = {self.pitch}")
        self.log.emit(self.prompt, "prompt")

    # ---- what the page sees ----
    def to_dict(self):
        maze = None
        if self.maze:
            maze = self.maze.to_dict() | {"cell_mm": self.layout.cell_mm, "segments": self.segments}
        return {
            "backend": self.backend,
            "frame": {"width": self.frame_w, "height": self.frame_h},
            "has_head": self.head is not None,
            "pitch": self.pitch,
            "pitch_limit": config.PITCH_LIMIT,
            "phase": self.phase,
            "step": PHASES.index(self.phase) + 1,
            "clicks": [list(p) for p in self.clicks],
            "corner_names": list(CORNER_NAMES),
            "rect_mm": list(self.rect_mm),
            "rect_presets": config.REF_PRESETS,
            "k": self.k,
            "sphero_mm": config.SPHERO_MM,
            "floor_end": self.floor_end_y is not None,
            "maze": maze,
            "prompt": self.prompt,
        }

    def set_prompt(self, text, level="prompt"):
        self.prompt = text
        self.log.emit(text, level)

    def go(self, phase):
        self.phase = phase
        if phase == "AIM":
            self.set_prompt(self.aim_prompt())
        elif phase == "SIZE":
            self.set_prompt(PROMPT_SIZE)
        elif phase == "CORNERS":
            self.clear_floor()
            self.prompt_corner()
        elif phase == "DONE":
            self.set_prompt(self.ready_text() + ". Click where the floor ends to keep the maze off a wall")

    def prompt_corner(self, warning=None):
        i = len(self.clicks)
        w, d = self.rect_mm
        text = f"Click the {CORNER_NAMES[i].upper()} corner of the {w:g} × {d:g} mm rectangle ({i + 1} of 4)"
        if warning:
            self.set_prompt(f"{warning}. {text}", "warn")
        else:
            self.set_prompt(text)

    def clear_floor(self):
        self.clicks = []
        self.floor = self.layout = self.maze = self.floor_end_y = None
        self.segments = []

    # ---- input ----
    def handle_click(self, x, y):
        """Returns True if the click did something."""
        if not (0 <= x < self.frame_w and 0 <= y < self.frame_h):
            return False
        if self.phase == "CORNERS":
            self.clicks.append((x, y))
            if len(self.clicks) < 4:
                self.prompt_corner()
                return True
            floor = FloorPlane.from_clicks(self.clicks, *self.rect_mm)
            if floor is None:
                self.clicks = []
                self.prompt_corner(PROMPT_BAD_CORNERS)
                return True
            self.floor, self.clicks = floor, []
            self.phase = "CHECK"
            self.build_maze()
            return True
        if self.phase in ("CHECK", "DONE") and self.floor is not None:
            y_end = self.floor.floor_point_from_pixel((x, y))
            if y_end is None:
                self.set_prompt(PROMPT_NOT_FLOOR, "warn")
                return True
            self.floor_end_y = y_end
            self.log.emit(f"floor ends {y_end:.0f} mm beyond the rectangle's near edge")
            self.build_maze()
            return True
        return False

    def handle_command(self, name, args=None):
        args = args or {}
        match name:
            case "next":
                if self.phase == "AIM":
                    self.go("SIZE")
                elif self.phase == "SIZE":
                    if ("w" in args or "d" in args) and not self.set_rect(
                            args.get("w", self.rect_mm[0]), args.get("d", self.rect_mm[1])):
                        return
                    self.go("CORNERS")
            case "back":
                previous = {"SIZE": "AIM", "CORNERS": "SIZE", "CHECK": "CORNERS", "DONE": "CHECK"}
                if self.phase in ("SIZE", "CORNERS"):
                    self.clear_floor()
                if self.phase == "DONE":
                    self.phase = "CHECK"
                    self.prompt_check()
                elif self.phase in previous:
                    self.go(previous[self.phase])
            case "set_rect":
                self.set_rect(args["w"], args["d"])
            case "undo":
                if self.phase == "CORNERS" and self.clicks:
                    self.clicks.pop()
                    self.prompt_corner()
            case "accept":
                if self.phase == "CHECK" and self.maze:
                    self.go("DONE")
            case "recalibrate":
                self.go("CORNERS")
            case "start_over":
                self.clear_floor()
                self.go("AIM")
            case "clear_floor_end":
                if self.floor_end_y is not None:
                    self.floor_end_y = None
                    self.log.emit("floor end cleared")
                    self.build_maze()
            case "new_maze":
                if self.maze is None:
                    self.log.emit("No maze yet: finish the setup steps first", "warn")
                else:
                    self.maze = generate_maze(self.maze.cols, self.maze.rows, self.rng)
                    self.segments = self.wall_segments()
                    self.log.emit("new maze")
            case "cell_bigger":
                self.change_k(config.K_STEP)
            case "cell_smaller":
                self.change_k(-config.K_STEP)
            case "tilt_up":
                self.tilt(-config.PITCH_STEP)
            case "tilt_down":
                self.tilt(config.PITCH_STEP)
            case _:
                raise ValueError(f"unknown command {name!r}")

    def set_rect(self, w, d):
        """Returns False (and says why) if the size is not a sensible number of mm."""
        lo, hi = config.REF_MIN_MM, config.REF_MAX_MM
        try:
            w, d = float(w), float(d)
        except (TypeError, ValueError):
            w = d = float("nan")
        if not (lo <= w <= hi and lo <= d <= hi):
            self.set_prompt(f"Enter the rectangle's size in mm: {lo}-{hi} on each side", "warn")
            return False
        self.rect_mm = (w, d)
        self.log.emit(f"rectangle = {w:g} × {d:g} mm")
        return True

    def tilt(self, delta):
        if self.head is None:
            self.log.emit("This camera has no head to tilt: move it by hand, then recalibrate", "warn")
            return
        wanted = self.pitch + delta
        new = clamp(wanted, -config.PITCH_LIMIT, config.PITCH_LIMIT)
        if new != self.pitch:
            self.pitch = new
            self.head.set_pitch(new)
            self.log.emit(f"pitch = {new}")
            if self.phase in ("CORNERS", "CHECK", "DONE"):   # the floor moved in the picture
                self.log.emit("The camera moved, so the floor has to be clicked again", "warn")
                self.go("CORNERS")
        if new != wanted:
            self.log.emit(f"pitch limit reached (±{config.PITCH_LIMIT}°)", "warn")

    def change_k(self, delta):
        new = clamp_k(self.k + delta)
        if new == self.k:
            self.log.emit(f"cell size already at its limit ({self.k:g} Spheros)", "warn")
            return
        self.k = new
        self.log.emit(f"cell = {self.k:g} Spheros ({self.k * config.SPHERO_MM / 10:.1f} cm)")
        if self.floor is not None:
            self.build_maze()

    # ---- the maze on the floor ----
    def ready_text(self):
        m = self.maze
        return f"Ready: {m.cols} × {m.rows} maze, cells {self.layout.cell_mm / 10:.1f} cm"

    def prompt_check(self):
        if self.maze is None:
            self.set_prompt(PROMPT_NO_FIT, "warn")
        else:
            self.set_prompt(f"Put the Sphero in a cell: each cell should be about {self.k:g} Spheros wide "
                            f"({self.layout.cell_mm / 10:.1f} cm). Does it look right?")

    def build_maze(self):
        cell_mm = self.k * config.SPHERO_MM
        self.layout = self.floor.layout_maze(self.frame_w, self.frame_h, cell_mm, self.floor_end_y)
        if self.layout is None:
            self.maze, self.segments = None, []
            if self.phase == "DONE":
                self.phase = "CHECK"
        else:
            self.maze = generate_maze(self.layout.cols, self.layout.rows, self.rng)
            self.segments = self.wall_segments()
            self.log.emit(f"{self.maze.cols}x{self.maze.rows} maze, cell {cell_mm:.0f} mm")
        if self.phase == "DONE":
            self.prompt = self.ready_text()
        else:
            self.prompt_check()

    def wall_segments(self):
        """Every wall as [x1, y1, x2, y2, thickness] in frame pixels: near walls thick, far walls thin."""
        cols, rows, cell = self.layout.cols, self.layout.rows, self.layout.cell_mm
        x0, y0 = self.layout.origin
        depth = rows * cell

        def ground(c, r):                 # grid corner -> floor mm; row 0 is the far side
            return (x0 + c * cell, y0 + depth - r * cell)

        ends = [(ground(c, r), ground(c + 1, r)) for r, row in enumerate(self.maze.h)
                for c, wall in enumerate(row) if wall]
        ends += [(ground(c, r), ground(c, r + 1)) for r, row in enumerate(self.maze.v)
                 for c, wall in enumerate(row) if wall]
        ends = np.array(ends, np.float64)                       # (N, 2 ends, 2)
        px, _ = self.floor.project(ends.reshape(-1, 2))
        mids = ends.mean(axis=1)
        p0, _ = self.floor.project(mids)
        p1, _ = self.floor.project(mids + [cell / 4, 0])
        px_per_mm = np.linalg.norm(p1 - p0, axis=1) / (cell / 4)
        thick = np.maximum(2, np.round(config.WALL_FRAC * cell * px_per_mm))
        px = px.reshape(-1, 4)
        return [[round(float(v), 1) for v in px[i]] + [int(thick[i])] for i in range(len(px))]
