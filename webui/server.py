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


def draw_maze(frame, maze):
    out = frame.copy()
    if maze:
        (ox, oy), s = maze.origin, maze.cell_px
        width = max(2, s // 40)
        for r, row in enumerate(maze.h):
            for c, wall in enumerate(row):
                if wall:
                    cv2.line(out, (ox + c * s, oy + r * s), (ox + (c + 1) * s, oy + r * s), (0, 255, 0), width)
        for r, row in enumerate(maze.v):
            for c, wall in enumerate(row):
                if wall:
                    cv2.line(out, (ox + c * s, oy + r * s), (ox + c * s, oy + (r + 1) * s), (0, 255, 0), width)
    return out


def create_app(state, frames, log, out_dir=Path("."), fps=config.STREAM_FPS):
    app = FastAPI()
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    pages = []  # one queue of outgoing messages per open page

    def save(path, image):
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), image)
        log.emit(f"saved {path.relative_to(out_dir)}")

    def handle(msg):
        if msg["type"] == "click":
            state.handle_click(float(msg["x"]), float(msg["y"]))
        elif msg["name"] == "screenshot":
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save(out_dir / config.SCREENSHOT_DIR / f"maze_{stamp}.png", draw_maze(frames.get_frame(), state.maze))
        elif msg["name"] == "save_frame":
            save(out_dir / config.SNAPSHOT_PATH, frames.get_frame())
        else:
            state.handle_command(msg["name"])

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
        queue = asyncio.Queue()
        queue.put_nowait({"type": "state", "state": state.to_dict()})
        log.subscribe(queue.put_nowait)  # replays recent history, then live lines
        pages.append(queue)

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
                for page in pages:  # send the full state after every change
                    page.put_nowait({"type": "state", "state": state.to_dict()})
        except WebSocketDisconnect:
            pass
        finally:
            sender.cancel()
            pages.remove(queue)
            log.unsubscribe(queue.put_nowait)

    return app
