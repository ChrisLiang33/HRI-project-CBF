import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import cv2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config

STATIC = Path(__file__).parent / "static"


def draw_maze(frame, segments):
    """The maze walls (frame-pixel segments from AppState.wall_segments) drawn on a copy of frame."""
    out = frame.copy()
    for x1, y1, x2, y2, t in segments:
        cv2.line(out, (round(x1), round(y1)), (round(x2), round(y2)), (0, 255, 0), t, cv2.LINE_AA)
    return out


def create_app(state, frames, log, sphero=None, out_dir=Path("."), fps=config.STREAM_FPS):
    app = FastAPI()
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    pages = []  # (event loop, queue of outgoing messages) per open page

    def snapshot():
        return state.to_dict() | {"sphero": sphero.to_dict() if sphero else None}

    def broadcast_state():
        """Send the full state to every page. Safe to call from any thread (the Sphero worker does)."""
        msg = {"type": "state", "state": snapshot()}
        for loop, queue in list(pages):
            loop.call_soon_threadsafe(queue.put_nowait, msg)

    if sphero:
        sphero.on_change = broadcast_state

    def save(path, image):
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), image)
        log.emit(f"saved {path.relative_to(out_dir)}")

    def handle(msg):
        if msg["type"] == "click":
            state.handle_click(float(msg["x"]), float(msg["y"]))
            return
        name = msg["name"]
        if name == "screenshot":
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save(out_dir / config.SCREENSHOT_DIR / f"maze_{stamp}.png", draw_maze(frames.get_frame(), state.segments))
        elif name == "save_frame":
            save(out_dir / config.SNAPSHOT_PATH, frames.get_frame())
        elif name.startswith("sphero_"):
            if sphero is None:
                log.emit("The Sphero panel is off", "warn")
            elif name == "sphero_connect":
                sphero.connect(msg.get("toy"))
            elif name == "sphero_disconnect":
                sphero.disconnect()
            elif name == "sphero_test":
                sphero.test_roll()
            else:
                raise ValueError(f"unknown command {name!r}")
        else:
            state.handle_command(name, msg)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/video.mjpg")
    def video(limit: int = 0):
        """Raw camera frames. ?limit=N stops after N frames (used by the tests)."""
        def stream():
            sent = 0
            while not limit or sent < limit:
                jpeg = cv2.imencode(".jpg", frames.get_frame(), [cv2.IMWRITE_JPEG_QUALITY, config.JPEG_QUALITY])[1]
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
                sent += 1
                time.sleep(1 / fps)
        return StreamingResponse(stream(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept()
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        queue.put_nowait({"type": "state", "state": snapshot()})

        def send_log(record):  # log lines can come from other threads
            loop.call_soon_threadsafe(queue.put_nowait, record)

        log.subscribe(send_log)  # replays recent history, then live lines
        pages.append((loop, queue))

        async def send_loop():
            while True:
                await socket.send_json(await queue.get())

        sender = asyncio.create_task(send_loop())
        try:
            while True:
                msg = await socket.receive_text()
                try:
                    handle(json.loads(msg))
                except Exception as exc:
                    log.emit(f"bad message {msg}: {exc}", "error")
                broadcast_state()  # send the full state after every change
        except WebSocketDisconnect:
            pass
        finally:
            sender.cancel()
            pages.remove((loop, queue))
            log.unsubscribe(send_log)

    return app
