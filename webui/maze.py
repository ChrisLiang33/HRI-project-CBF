import random
from dataclasses import dataclass

from . import config


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def clamp_k(k):
    return clamp(k, config.K_MIN, config.K_MAX)


@dataclass
class Maze:
    """Walls of a cols x rows grid. Row 0 is the far side of the floor (the top of the picture).
    h[r][c]: wall along grid line r above cell (r, c); there are rows + 1 lines.
    v[r][c]: wall along grid line c left of cell (r, c); there are cols + 1 lines.
    The entrance is a gap in the top-left cell's far wall, the exit in the bottom-right cell's near wall."""
    cols: int
    rows: int
    h: list
    v: list

    def to_dict(self):
        return {"cols": self.cols, "rows": self.rows, "walls": {"h": self.h, "v": self.v}}


def generate_maze(cols, rows, rng=None):
    """A perfect maze (every cell reachable, no loops), carved by a depth-first backtracker."""
    rng = rng or random.Random()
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
    h[0][0] = False                    # entrance: far-left
    h[rows][cols - 1] = False          # exit: near-right
    return Maze(cols, rows, h, v)
