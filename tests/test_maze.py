import random

import pytest

from webui.maze import clamp_k, generate_maze


def maze(cols=10, rows=6, seed=0):
    return generate_maze(cols, rows, random.Random(seed))


def test_k_limits():
    assert clamp_k(0.5) == 1.5
    assert clamp_k(9) == 4.0
    assert clamp_k(2.5) == 2.5


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("cols, rows", [(10, 6), (18, 10), (3, 3), (30, 30)])
def test_maze_is_perfect(seed, cols, rows):
    m = maze(cols, rows, seed)
    # every cell reachable from (0, 0)
    seen, todo = {(0, 0)}, [(0, 0)]
    while todo:
        r, c = todo.pop()
        steps = [(r - 1, c, m.h[r][c]), (r + 1, c, m.h[r + 1][c]), (r, c - 1, m.v[r][c]), (r, c + 1, m.v[r][c + 1])]
        for nr, nc, wall in steps:
            if 0 <= nr < rows and 0 <= nc < cols and not wall and (nr, nc) not in seen:
                seen.add((nr, nc))
                todo.append((nr, nc))
    assert len(seen) == m.cols * m.rows
    # exactly cols*rows - 1 open internal walls (a tree: no loops)
    open_h = sum(not w for row in m.h[1:-1] for w in row)
    open_v = sum(not w for row in m.v for w in row[1:-1])
    assert open_h + open_v == m.cols * m.rows - 1


def test_wall_shape_borders_entrance_and_exit():
    m = maze()
    h, v = m.to_dict()["walls"]["h"], m.to_dict()["walls"]["v"]
    assert len(h) == m.rows + 1 and all(len(row) == m.cols for row in h)
    assert len(v) == m.rows and all(len(row) == m.cols + 1 for row in v)
    assert h[0] == [False] + [True] * (m.cols - 1)       # entrance: far-left
    assert h[-1] == [True] * (m.cols - 1) + [False]      # exit: near-right
    assert all(row[0] and row[-1] for row in v)


def test_seeds():
    assert maze(seed=42).to_dict() == maze(seed=42).to_dict()
    assert len({str(maze(18, 10, i).h) for i in range(10)}) >= 9
