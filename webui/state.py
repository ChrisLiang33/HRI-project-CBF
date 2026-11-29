import math
import random

from . import config
from .maze import clamp, clamp_k, generate_maze, size_maze

PROMPT_CENTER = "Click the center of the sphero"
PROMPT_EDGE = "Now click a point on its edge"
PROMPT_TOO_SMALL = "Too close to the center — click a point on the sphero's edge"


class AppState:
    def __init__(self, frame_size, head, log, backend="fake",
                 pitch=config.PITCH, k=config.CELL_IN_SPHEROS, seed=None):
        self.frame_w, self.frame_h = frame_size
        self.head = head
        self.log = log
        self.backend = backend
        self.pitch = clamp(pitch, -config.PITCH_LIMIT, config.PITCH_LIMIT)
        self.k = clamp_k(k)
        self.rng = random.Random(seed)
        self.phase = "WAIT_CENTER"
        self.center = self.diameter_px = self.maze = None
        self.prompt = PROMPT_CENTER

    def start(self):
        self.head.set_pitch(self.pitch)
        self.log.emit(f"pitch = {self.pitch}")
        self.log.emit(self.prompt, "prompt")

    def to_dict(self):
        return {
            "backend": self.backend,
            "frame": {"width": self.frame_w, "height": self.frame_h},
            "pitch": self.pitch,
            "pitch_limit": config.PITCH_LIMIT,
            "calibration": {"phase": self.phase,
                            "center": list(self.center) if self.center else None,
                            "diameter_px": self.diameter_px},
            "k": self.k,
            "maze": self.maze.to_dict() if self.maze else None,
            "prompt": self.prompt,
        }

    def handle_click(self, x, y):
        """Returns True if the click did something."""
        if not (0 <= x < self.frame_w and 0 <= y < self.frame_h):
            return False
        if self.phase == "WAIT_CENTER":
            self.center = (x, y)
            self.phase = "WAIT_EDGE"
            self.set_prompt(PROMPT_EDGE)
            return True
        if self.phase == "WAIT_EDGE":
            radius = math.hypot(x - self.center[0], y - self.center[1])
            if radius < config.MIN_RADIUS_PX:
                self.set_prompt(PROMPT_TOO_SMALL, "warn")
            else:
                self.diameter_px = 2 * radius
                self.phase = "CALIBRATED"
                self.build_maze()
            return True
        return False  # calibrated: use Recalibrate

    def handle_command(self, name):
        if name == "tilt_up":
            self.tilt(-config.PITCH_STEP)
        elif name == "tilt_down":
            self.tilt(config.PITCH_STEP)
        elif name == "cell_bigger":
            self.change_k(config.K_STEP)
        elif name == "cell_smaller":
            self.change_k(-config.K_STEP)
        elif name == "new_maze":
            if self.maze is None:
                self.log.emit("No maze yet — calibrate first (click the sphero's center, then its edge)", "warn")
            else:
                self.maze = generate_maze(self.maze, self.rng)
                self.log.emit("new maze")
        elif name == "recalibrate":
            self.recalibrate()
        else:
            raise ValueError(f"unknown command {name!r}")

    def recalibrate(self):
        self.phase = "WAIT_CENTER"
        self.center = self.diameter_px = self.maze = None
        self.set_prompt(PROMPT_CENTER)

    def set_prompt(self, text, level="prompt"):
        self.prompt = text
        self.log.emit(text, level)

    def tilt(self, delta):
        wanted = self.pitch + delta
        new = clamp(wanted, -config.PITCH_LIMIT, config.PITCH_LIMIT)
        if new != self.pitch:
            self.pitch = new
            self.head.set_pitch(new)
            self.log.emit(f"pitch = {new}")
            if self.phase != "WAIT_CENTER":
                self.log.emit("Pitch changed — press c to recalibrate", "warn")
        if new != wanted:
            self.log.emit(f"pitch limit reached (±{config.PITCH_LIMIT}°)", "warn")

    def change_k(self, delta):
        new = clamp_k(self.k + delta)
        if new == self.k:
            self.log.emit(f"cell size already at its limit (k = {self.k:g})", "warn")
            return
        self.k = new
        self.log.emit(f"CELL_IN_SPHEROS = {self.k:g}")
        if self.phase == "CALIBRATED":
            self.build_maze()

    def build_maze(self):
        self.maze = generate_maze(size_maze(self.frame_w, self.frame_h, self.diameter_px, self.k), self.rng)
        m = self.maze
        self.log.emit(f"sphero diameter = {round(self.diameter_px)}px -> {m.cols}x{m.rows} maze, cell {m.cell_px}px")
        self.prompt = f"Calibrated: d = {round(self.diameter_px)} px → {m.cols} × {m.rows} maze, cell {m.cell_px} px"
