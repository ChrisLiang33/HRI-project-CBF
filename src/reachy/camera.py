"""Camera helpers: exposure setup, frame clean-up, sphero detection, and a plain viewer.

Run this file directly for the plain camera viewer (press q to quit).
"""
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np


class CameraExposure:
    """Turns on the camera's auto-exposure priority using `uvc-util` (see README)."""

    # Expects uvc-util cloned and built in this folder: src/reachy/uvc-util/src/uvc-util
    UVC_UTIL = str(Path(__file__).resolve().parent / "uvc-util" / "src" / "uvc-util")
    CAMERA = "Reachy Mini Camera"

    def enable(self):
        if not Path(self.UVC_UTIL).exists():
            print(f"[warn] uvc-util not found at {self.UVC_UTIL}; skipping auto-exposure setup")
            return
        get = subprocess.run([self.UVC_UTIL, "-N", self.CAMERA, "-o", "auto-exposure-priority"],
                             capture_output=True, text=True)
        if get.returncode == 0 and get.stdout.strip() == "1":
            return  # already on
        res = subprocess.run([self.UVC_UTIL, "-N", self.CAMERA, "-s", "auto-exposure-priority=1"],
                             capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[warn] couldn't set auto-exposure (exit {res.returncode}): "
                  f"{(res.stderr or res.stdout).strip()}")


class FrameEnhancer:
    """Noise reduction and gamma correction for the camera feed."""

    def __init__(self, gamma=1.5):
        self.lut = np.array([(i / 255.0) ** (1.0 / gamma) * 255 for i in range(256)], dtype=np.uint8)
        self._avg = None

    def enhance(self, frame):
        f = frame.astype(np.float32)
        # Exponential moving average across frames: cuts noise, costs a little motion smear
        self._avg = f if self._avg is None else cv2.addWeighted(self._avg, 0.7, f, 0.3, 0)
        out = cv2.LUT(np.clip(self._avg, 0, 255).astype(np.uint8), self.lut)
        return cv2.bilateralFilter(out, d=5, sigmaColor=40, sigmaSpace=5)


class SpheroDetector:
    """Finds the sphero in a frame. Not used for sizing any more (the maze is sized in mm from the
    floor calibration); kept for the planned sphero tracking."""

    def find(self, frame):
        """Return (x, y, r) of the strongest circle in the plausible size range, or None."""
        # Work on a small copy (Hough on full-res frames is slow), then scale results back up.
        h = frame.shape[0]
        k = 240.0 / h
        small = cv2.resize(frame, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        gray = cv2.medianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), 5)
        c = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=60,
                             param1=100, param2=30,
                             minRadius=int(0.02 * 240), maxRadius=int(0.12 * 240))
        if c is None:
            return None
        x, y, r = c[0][0]
        return (x / k, y / k, r / k)

    def is_stable(self, dets):
        """True once ~10 recent detections agree on size AND position (filters out stray circles)."""
        if len(dets) < 10:
            return False
        a = np.array(dets)
        r = np.median(a[:, 2])
        return a[:, 2].std() < 0.08 * r and a[:, 0].std() < 0.5 * r and a[:, 1].std() < 0.5 * r


class CameraViewer:
    """Plain live view of the Reachy camera, cleaned up by a FrameEnhancer."""

    def __init__(self, robot, enhancer=None, window="Reachy Mini"):
        self.robot = robot
        self.enhancer = enhancer or FrameEnhancer()
        self.window = window

    def run(self):
        try:
            while True:
                frame = self.robot.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                cv2.imshow(self.window, self.enhancer.enhance(frame))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
        finally:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    from robot import ReachyRobot

    with ReachyRobot(media_backend="default") as robot:
        CameraViewer(robot).run()
