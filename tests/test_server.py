import cv2
import pytest
from fastapi.testclient import TestClient

from webui.backends import make_fake_backends
from webui.log import LogBus
from webui.server import create_app
from webui.state import AppState


@pytest.fixture
def setup(tmp_path):
    frames, head = make_fake_backends(640, 360)
    log = LogBus()
    state = AppState(frames.size(), head, log, seed=3)
    state.start()
    return TestClient(create_app(state, frames, log, out_dir=tmp_path, fps=200)), state, tmp_path


def wait_for(ws, check):
    for _ in range(50):
        msg = ws.receive_json()
        if check(msg):
            return msg
    raise AssertionError("message never arrived")


def is_state(msg):
    return msg["type"] == "state"


def test_index(setup):
    client, _, _ = setup
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "app.js" in r.text
    assert client.get("/static/app.js").status_code == 200


def test_ws(setup):
    client, state, _ = setup
    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()  # state first, then recent log lines
        assert is_state(first) and first["state"]["calibration"]["phase"] == "WAIT_CENTER"
        assert ws.receive_json()["text"] == "pitch = 26"

        ws.send_json({"type": "click", "x": 320, "y": 180})
        assert wait_for(ws, is_state)["state"]["calibration"]["phase"] == "WAIT_EDGE"
        ws.send_json({"type": "click", "x": 340, "y": 180})
        assert wait_for(ws, is_state)["state"]["maze"]["walls"]["h"]

        ws.send_json({"type": "command", "name": "tilt_down"})
        assert wait_for(ws, is_state)["state"]["pitch"] == 28
        assert state.head.get_pitch() == 28


def test_ws_bad_messages_are_logged_not_fatal(setup):
    client, _, _ = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_text("not json")
        ws.send_json({"type": "command", "name": "fly"})
        ws.send_json({"type": "click", "x": "abc"})
        assert wait_for(ws, lambda m: m.get("level") == "error")
        ws.send_json({"type": "command", "name": "tilt_down"})
        assert wait_for(ws, lambda m: is_state(m) and m["state"]["pitch"] == 28)


def test_mjpeg(setup):
    client, _, _ = setup
    r = client.get("/video.mjpg?limit=1")
    assert r.headers["content-type"].startswith("multipart/x-mixed-replace")
    header, jpeg = r.content.split(b"\r\n\r\n", 1)
    assert header.startswith(b"--frame")
    assert jpeg[:2] == b"\xff\xd8"


def test_screenshot_and_save_frame(setup):
    client, _, tmp = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "click", "x": 320, "y": 180})
        ws.send_json({"type": "click", "x": 340, "y": 180})
        ws.send_json({"type": "command", "name": "screenshot"})
        ws.send_json({"type": "command", "name": "save_frame"})
        wait_for(ws, lambda m: m.get("text") == "saved snapshot.png")

    shot = cv2.imread(str(next((tmp / "screenshots").glob("maze_*.png"))))
    raw = cv2.imread(str(tmp / "snapshot.png"))
    assert shot.shape == raw.shape == (360, 640, 3)

    def green(img):
        return int(((img[:, :, 1] > 200) & (img[:, :, 0] < 80) & (img[:, :, 2] < 80)).sum())
    assert green(shot) > 100 and green(raw) == 0  # the maze is drawn on the screenshot only
