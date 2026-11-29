import random

import pytest

from webui.maze import clamp_k, generate_maze, size_maze

W, H = 1920, 1080


def maze(d=64, k=2.5, seed=0):
    return generate_maze(size_maze(W, H, d, k), random.Random(seed))


@pytest.mark.parametrize("d, k, cell, cols, rows", [
    (64, 2.5, 160, 10, 6),     # floor(0.9*1920/160)=10, floor(0.9*1080/160)=6
    (64, 1.5, 96, 18, 10),
    (300, 4.0, 1200, 3, 3),    # clamped up to 3
    (20, 1.5, 30, 30, 30),     # clamped down to 30 (57 x 32 before clamping)
])
def test_sizing(d, k, cell, cols, rows):
    s = size_maze(W, H, d, k)
    assert (s.cell_px, s.cols, s.rows) == (cell, cols, rows)


def test_k_limits():
    assert clamp_k(0.5) == 1.5
    assert clamp_k(9) == 4.0
    assert clamp_k(2.5) == 2.5


@pytest.mark.parametrize("d, k", [(64, 2.5), (50, 1.5), (300, 4.0)])
def test_centered(d, k):
    s = size_maze(W, H, d, k)
    assert abs(s.origin[0] - (W - s.cols * s.cell_px) / 2) <= 0.5
    assert abs(s.origin[1] - (H - s.rows * s.cell_px) / 2) <= 0.5


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("d, k", [(64, 2.5), (64, 1.5), (300, 4.0), (20, 1.5)])
def test_maze_is_perfect(seed, d, k):
    m = maze(d, k, seed)
    # every cell reachable from (0, 0)
    seen, todo = {(0, 0)}, [(0, 0)]
    while todo:
        r, c = todo.pop()
        steps = [(r - 1, c, m.h[r][c]), (r + 1, c, m.h[r + 1][c]), (r, c - 1, m.v[r][c]), (r, c + 1, m.v[r][c + 1])]
        for nr, nc, wall in steps:
            if not wall and (nr, nc) not in seen:
                seen.add((nr, nc))
                todo.append((nr, nc))
    assert len(seen) == m.cols * m.rows
    # exactly cols*rows - 1 open internal walls (a tree: no loops)
    open_h = sum(not w for row in m.h[1:-1] for w in row)
    open_v = sum(not w for row in m.v for w in row[1:-1])
    assert open_h + open_v == m.cols * m.rows - 1


def test_wall_shape_and_borders():
    m = maze()
    h, v = m.to_dict()["walls"]["h"], m.to_dict()["walls"]["v"]
    assert len(h) == m.rows + 1 and all(len(row) == m.cols for row in h)
    assert len(v) == m.rows and all(len(row) == m.cols + 1 for row in v)
    assert all(h[0]) and all(h[-1]) and all(row[0] and row[-1] for row in v)


def test_seeds():
    assert maze(seed=42).to_dict() == maze(seed=42).to_dict()
    assert len({str(maze(64, 1.5, i).h) for i in range(10)}) >= 9
