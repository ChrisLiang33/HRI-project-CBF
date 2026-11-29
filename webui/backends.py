import subprocess
import sys
import time
import urllib.request
from typing import Protocol

import cv2
import numpy as np

from . import config


class FrameSource(Protocol):
    def size(self) -> tuple: ...           # (width, height)
    def get_frame(self) -> np.ndarray: ...  # BGR uint8, H x W x 3


class HeadDriver(Protocol):
    def set_pitch(self, degrees: float) -> None: ...
    def get_pitch(self) -> float: ...


# fakes (no hardware)

class FakeHeadDriver:
    def __init__(self, pitch=0.0):
        self.pitch = pitch
        self.calls = []  # every pitch sent, for tests

    def set_pitch(self, degrees):
        self.calls.append(degrees)
        self.pitch = degrees

    def get_pitch(self):
        return self.pitch


class FakeFrameSource:
    def __init__(self, width=1920, height=1080, head=None):
        self.w, self.h, self.head = width, height, head
        noise = np.random.default_rng(0).normal(200, 6, (height, width, 1))
        self.table = np.repeat(noise.clip(0, 255).astype(np.uint8), 3, axis=2)
        self.count = 0

    def size(self):
        return self.w, self.h

    def get_frame(self):
        self.count += 1
        frame = self.table.copy()
        shift = int((self.head.get_pitch() - config.PITCH) * 12) if self.head else 0
        cv2.circle(frame, (self.w // 2, self.h // 2 - shift), 30, (70, 70, 75), -1, cv2.LINE_AA)
        cv2.putText(frame, f"FAKE frame {self.count}", (20, self.h - 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (90, 90, 90), 2)
        return frame


def make_fake_backends(width=1920, height=1080):
    head = FakeHeadDriver(config.PITCH)
    return FakeFrameSource(width, height, head), head


# real Reachy Mini

def daemon_running():
    try:
        return b"running" in urllib.request.urlopen(config.DAEMON_STATUS_URL, timeout=2).read()
    except Exception:
        return False


class ReachyFrameSource:
    def __init__(self, mini):
        self.mini = mini
        self.last = None
        for _ in range(50):  # wait up to ~2.5 s for the first frame
            if self.get_frame() is not None:
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("no frame from the Reachy camera")

    def size(self):
        return self.last.shape[1], self.last.shape[0]

    def get_frame(self):
        frame = self.mini.media.get_frame()
        if frame is not None:
            self.last = frame.copy()
        return self.last


class ReachyHeadDriver:
    def __init__(self, mini):
        self.mini = mini
        self.pitch = 0.0

    def set_pitch(self, degrees):
        from reachy_mini.utils import create_head_pose
        pose = create_head_pose(x=config.HEAD_X_MM, pitch=degrees, mm=True, degrees=True)
        self.mini.goto_target(head=pose, duration=0.3)
        self.pitch = degrees

    def get_pitch(self):
        return self.pitch


def make_reachy_backends(project_root):
    from reachy_mini import ReachyMini
    try:
        subprocess.run([sys.executable, str(project_root / "reachy_setup.py")], check=True, timeout=15)
    except Exception as exc:
        print(f"warning: camera exposure helper failed ({exc}); the image may be darker", flush=True)
    mini = ReachyMini()
    time.sleep(1.0)
    return ReachyFrameSource(mini), ReachyHeadDriver(mini)
