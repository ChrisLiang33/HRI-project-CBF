import math
import random
from dataclasses import dataclass

from . import config


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def clamp_k(k):
    return clamp(k, config.K_MIN, config.K_MAX)


@dataclass
class Maze:
    cols: int
    rows: int
    cell_px: int
    origin: tuple
    h: list = None
    v: list = None

    def to_dict(self):
        return {"cols": self.cols, "rows": self.rows, "cell_px": self.cell_px,
                "origin": list(self.origin), "walls": {"h": self.h, "v": self.v}}


def size_maze(frame_w, frame_h, diameter_px, k):
    cell = max(1, round(k * diameter_px))
    cols = clamp(math.floor(config.MAZE_FILL * frame_w / cell), config.GRID_MIN, config.GRID_MAX)
    rows = clamp(math.floor(config.MAZE_FILL * frame_h / cell), config.GRID_MIN, config.GRID_MAX)
    origin = ((frame_w - cols * cell) // 2, (frame_h - rows * cell) // 2)
    return Maze(cols, rows, cell, origin)


def generate_maze(size, rng=None):
    rng = rng or random.Random()
    cols, rows = size.cols, size.rows
    h = [[True] * cols for _ in range(rows + 1)]
    v = [[True] * (cols + 1) for _ in range(rows)]
    visited = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        r, c = stack[-1]
        options = [(nr, nc) for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                   if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in visited]
        if not options:
            stack.pop()
            continue
        nr, nc = rng.choice(options)
        if nr != r:
            h[max(r, nr)][c] = False   # knock out the wall between the two rows
        else:
            v[r][max(c, nc)] = False   # knock out the wall between the two columns
        visited.add((nr, nc))
        stack.append((nr, nc))
    return Maze(cols, rows, size.cell_px, size.origin, h, v)
