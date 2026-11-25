"""The maze itself: a grid of cells with open passages, carved by a depth-first backtracker.

No robot, camera or drawing imports, so it can be used and tested on its own.
Grid coordinates are (col, row). Row 0 is the top of the picture / the far side.
"""
import random


class Maze:
    # (dcol, drow, direction to leave a cell, direction to enter the neighbour)
    STEPS = ((1, 0, "E", "W"), (-1, 0, "W", "E"), (0, 1, "S", "N"), (0, -1, "N", "S"))

    def __init__(self, cols, rows, seed=None):
        self.cols = cols
        self.rows = rows
        self.passages = self._carve(seed)

    def regenerate(self, seed=None):
        """New random maze, same size."""
        self.passages = self._carve(seed)

    def _carve(self, seed):
        rng = random.Random(seed)
        cols, rows = self.cols, self.rows
        passages = {(c, r): set() for c in range(cols) for r in range(rows)}
        visited, stack = {(0, 0)}, [(0, 0)]
        while stack:
            c, r = stack[-1]
            nbrs = [(c + dc, r + dr, d, o)
                    for dc, dr, d, o in self.STEPS
                    if 0 <= c + dc < cols and 0 <= r + dr < rows
                    and (c + dc, r + dr) not in visited]
            if nbrs:
                nc, nr, d, o = rng.choice(nbrs)
                passages[(c, r)].add(d)
                passages[(nc, nr)].add(o)
                visited.add((nc, nr))
                stack.append((nc, nr))
            else:
                stack.pop()
        passages[(0, 0)].add("N")                      # entrance (top-left)
        passages[(cols - 1, rows - 1)].add("S")        # exit (bottom-right)
        return passages

    def segments(self):
        """Walls as ((c0, r0), (c1, r1)) in grid units."""
        segs = []
        for (c, r), dirs in self.passages.items():
            if "N" not in dirs:
                segs.append(((c, r), (c + 1, r)))
            if "W" not in dirs:
                segs.append(((c, r), (c, r + 1)))
            if c == self.cols - 1 and "E" not in dirs:
                segs.append(((c + 1, r), (c + 1, r + 1)))
            if r == self.rows - 1 and "S" not in dirs:
                segs.append(((c, r + 1), (c + 1, r + 1)))
        return segs
