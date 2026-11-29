import pytest

from webui.backends import FakeHeadDriver
from webui.log import LogBus
from webui.state import AppState


@pytest.fixture
def app():
    s = AppState((1920, 1080), FakeHeadDriver(), LogBus(), pitch=26, k=2.5, seed=7)
    s.start()
    return s


def last_line(app):
    return app.log.history[-1]["text"]


def calibrate(app):
    app.handle_click(960, 540)
    app.handle_click(992, 540)  # 32 px away -> d = 64


def test_start(app):
    assert app.head.calls == [26]
    assert app.log.history[0]["text"] == "pitch = 26"
    assert app.prompt == "Click the center of the sphero"


def test_center_then_edge(app):
    assert app.handle_click(960, 540)
    assert app.phase == "WAIT_EDGE" and app.center == (960, 540)
    assert app.prompt == "Now click a point on its edge"
    app.handle_click(992, 540)
    assert app.phase == "CALIBRATED" and app.diameter_px == 64
    assert (app.maze.cols, app.maze.rows, app.maze.cell_px) == (10, 6, 160)
    assert app.prompt == "Calibrated: d = 64 px → 10 × 6 maze, cell 160 px"
    assert last_line(app) == "sphero diameter = 64px -> 10x6 maze, cell 160px"


def test_tiny_radius_rejected(app):
    app.handle_click(960, 540)
    app.handle_click(961, 541)
    assert app.phase == "WAIT_EDGE" and app.maze is None
    assert "Too close" in app.prompt


def test_outside_clicks_ignored(app):
    for x, y in [(-1, 10), (10, -1), (1920, 10), (10, 1080)]:
        assert not app.handle_click(x, y)
    assert app.phase == "WAIT_CENTER"


def test_clicks_when_calibrated_do_nothing(app):
    calibrate(app)
    before = app.to_dict()
    assert not app.handle_click(100, 100)
    assert app.to_dict() == before


def test_recalibrate(app):
    calibrate(app)
    app.handle_command("recalibrate")
    assert app.phase == "WAIT_CENTER"
    assert app.maze is None and app.center is None and app.diameter_px is None


def test_tilt(app):
    app.handle_command("tilt_down")
    assert app.pitch == 28 and app.head.calls[-1] == 28 and last_line(app) == "pitch = 28"
    app.handle_command("tilt_up")
    app.handle_command("tilt_up")
    assert app.pitch == 24 and app.head.calls[-1] == 24 and last_line(app) == "pitch = 24"


def test_tilt_clamps(app):
    for _ in range(10):
        app.handle_command("tilt_down")
    assert app.pitch == 35 and max(app.head.calls) == 35
    assert "pitch limit" in last_line(app)
    for _ in range(40):
        app.handle_command("tilt_up")
    assert app.pitch == -35 and min(app.head.calls) == -35


def test_tilt_after_calibration_warns(app):
    calibrate(app)
    app.handle_command("tilt_down")
    assert "press c to recalibrate" in last_line(app)


def test_cell_resize(app):
    calibrate(app)
    app.handle_command("cell_smaller")
    assert app.k == 2.25 and app.maze.cell_px == round(2.25 * 64)
    app.handle_command("cell_bigger")
    app.handle_command("cell_bigger")
    assert app.k == 2.75 and app.maze.cell_px == round(2.75 * 64)
    for _ in range(20):
        app.handle_command("cell_bigger")
    assert app.k == 4.0
    for _ in range(20):
        app.handle_command("cell_smaller")
    assert app.k == 1.5


def test_new_maze_keeps_size_changes_walls(app):
    calibrate(app)
    first = app.maze.to_dict()
    app.handle_command("new_maze")
    second = app.maze.to_dict()
    for key in ("cols", "rows", "cell_px", "origin"):
        assert first[key] == second[key]
    assert first["walls"] != second["walls"]


def test_new_maze_before_calibration(app):
    app.handle_command("new_maze")
    assert app.maze is None and "calibrate first" in last_line(app)
