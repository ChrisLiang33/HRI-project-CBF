import pytest

from webui.backends import FakeFrameSource, FakeHeadDriver
from webui.log import LogBus
from webui.state import AppState

FRAME = (1920, 1080)
CORNERS = FakeFrameSource(*FRAME).rect_corners()   # the fake floor rectangle, in click order


def make(head=True, **kw):
    s = AppState(FRAME, FakeHeadDriver() if head else None, LogBus(), pitch=26, k=2.5, seed=7, **kw)
    s.start()
    return s


@pytest.fixture
def app():
    return make()


def to_corners(app):
    app.handle_command("next")
    app.handle_command("next", {"w": 600, "d": 400})


def calibrate(app):
    to_corners(app)
    for x, y in CORNERS:
        app.handle_click(x, y)


def lines(app):
    return [r["text"] for r in app.log.history]


def test_starts_on_aim_with_head(app):
    assert app.head.calls == [26]
    assert app.phase == "AIM" and app.to_dict()["step"] == 1
    assert app.prompt.startswith("Tilt the head")


def test_hand_aimed_camera_has_no_head():
    s = make(head=False)
    assert s.prompt.startswith("Point the camera") and not s.to_dict()["has_head"]
    s.handle_command("tilt_down")
    assert s.pitch == 26 and "no head to tilt" in lines(s)[-1]


def test_steps_in_order(app):
    app.handle_command("next")
    assert app.phase == "SIZE"
    app.handle_command("next", {"w": "279.4", "d": "215.9"})
    assert app.phase == "CORNERS" and app.rect_mm == (279.4, 215.9)
    assert app.prompt == "Click the NEAR-LEFT corner of the 279.4 × 215.9 mm rectangle (1 of 4)"


@pytest.mark.parametrize("w, d", [(0, 400), (600, -1), ("abc", 400), (600, 99999)])
def test_bad_rectangle_size_stays_on_size(app, w, d):
    app.handle_command("next")
    app.handle_command("next", {"w": w, "d": d})
    assert app.phase == "SIZE" and app.rect_mm == (600, 400)
    assert "Enter the rectangle's size" in app.prompt


def test_corner_prompts_and_undo(app):
    to_corners(app)
    app.handle_click(*CORNERS[0])
    assert "NEAR-RIGHT" in app.prompt and "(2 of 4)" in app.prompt
    app.handle_command("undo")
    assert app.clicks == [] and "NEAR-LEFT" in app.prompt


def test_four_corners_build_a_perspective_maze(app):
    calibrate(app)
    d = app.to_dict()
    assert d["phase"] == "CHECK" and d["step"] == 4 and d["clicks"] == []
    m = d["maze"]
    assert m["cols"] >= 3 and m["rows"] >= 3 and m["cell_mm"] == 2.5 * 73
    assert "18.2 cm" in app.prompt
    # walls are in frame pixels, on screen, near walls drawn thicker than far ones
    assert all(0 <= x <= FRAME[0] and 0 <= y <= FRAME[1]
               for x1, y1, x2, y2, _ in m["segments"] for x, y in ((x1, y1), (x2, y2)))
    near = max(m["segments"], key=lambda s: s[1])
    far = min(m["segments"], key=lambda s: s[1])
    assert near[4] > far[4]


def test_corners_in_the_wrong_order_are_rejected(app):
    to_corners(app)
    for x, y in [CORNERS[0], CORNERS[2], CORNERS[1], CORNERS[3]]:
        app.handle_click(x, y)
    assert app.phase == "CORNERS" and app.clicks == [] and app.floor is None
    assert "don't make the rectangle" in app.prompt


def test_accept_then_floor_end(app):
    calibrate(app)
    rows = app.maze.rows
    app.handle_command("accept")
    assert app.phase == "DONE" and app.prompt.startswith("Ready:")
    app.handle_click(960, 100)                     # above the horizon: not floor
    assert "isn't floor" in app.prompt and app.floor_end_y is None
    app.handle_click(960, 560)                     # just beyond the rectangle
    assert app.floor_end_y is not None and app.maze.rows < rows
    app.handle_command("clear_floor_end")
    assert app.floor_end_y is None and app.maze.rows == rows


def test_cell_size_rebuilds_the_maze(app):
    calibrate(app)
    cols = app.maze.cols
    app.handle_command("cell_bigger")
    assert app.k == 2.75 and app.maze.cols <= cols and app.layout.cell_mm == 2.75 * 73
    for _ in range(20):
        app.handle_command("cell_bigger")
    assert app.k == 4.0 and "limit" in lines(app)[-1]


def test_new_maze_needs_calibration(app):
    app.handle_command("new_maze")
    assert "finish the setup" in lines(app)[-1]
    calibrate(app)
    before = app.maze.to_dict()
    app.handle_command("new_maze")
    assert app.maze.to_dict() != before


def test_tilting_after_calibration_asks_for_corners_again(app):
    calibrate(app)
    app.handle_command("tilt_down")
    assert app.pitch == 28 and app.head.calls[-1] == 28
    assert app.phase == "CORNERS" and app.maze is None


def test_pitch_limit(app):
    for _ in range(30):
        app.handle_command("tilt_down")
    assert app.pitch == 35 and "pitch limit" in lines(app)[-1]


def test_back_and_start_over(app):
    calibrate(app)
    app.handle_command("back")
    assert app.phase == "CORNERS" and app.maze is None
    app.handle_command("back")
    assert app.phase == "SIZE"
    app.handle_command("start_over")
    assert app.phase == "AIM"


def test_outside_clicks_ignored(app):
    to_corners(app)
    for x, y in [(-1, 10), (10, -1), (1920, 10), (10, 1080)]:
        assert not app.handle_click(x, y)
    assert app.clicks == []


def test_unknown_command(app):
    with pytest.raises(ValueError):
        app.handle_command("fly")
