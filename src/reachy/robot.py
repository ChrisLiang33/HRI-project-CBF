"""The Reachy Mini robot: head pose, camera frames, and a hello gesture.

Run this file directly for the smoke test (tilts the head, raises the antennae, returns to neutral).
"""
import time

import numpy as np
from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose


class ReachyRobot:
    """Context manager around ReachyMini that remembers the head pitch.

    Extra keyword arguments (e.g. media_backend="default") go straight to ReachyMini.
    """

    def __init__(self, pitch=26, head_x_mm=-3, pitch_step=2, pitch_limit=35, **mini_kwargs):
        self.pitch = pitch              # degrees; positive should look down (flip sign if it tilts up)
        self.head_x_mm = head_x_mm      # shift head along x in mm (SDK x = forward, so negative = back)
        self.pitch_step = pitch_step    # degrees per key press
        self.pitch_limit = pitch_limit  # head's safe range is roughly +/-35-40 degrees
        self._mini_kwargs = mini_kwargs
        self._context = None
        self._mini = None

    def __enter__(self):
        self._context = ReachyMini(**self._mini_kwargs)
        self._mini = self._context.__enter__()
        return self

    def __exit__(self, *exc):
        return self._context.__exit__(*exc)

    def get_frame(self):
        """Latest camera frame, or None if there isn't one yet."""
        return self._mini.media.get_frame()

    def set_pitch(self, duration=None):
        """Point the head at self.pitch. With a duration the move is smooth but blocks;
        without one it is immediate and non-blocking, so key taps aren't missed."""
        pose = create_head_pose(x=self.head_x_mm, pitch=self.pitch, degrees=True, mm=True)
        if duration is None:
            self._mini.set_target(head=pose)
        else:
            self._mini.goto_target(head=pose, duration=duration)

    def tilt(self, direction):
        """Nudge the pitch one step (+1 = down, -1 = up), clamped to the safe range."""
        step = direction * self.pitch_step
        self.pitch = max(-self.pitch_limit, min(self.pitch_limit, self.pitch + step))
        self.set_pitch()

    def hello(self):
        """Smoke test: tilt the head, raise the antennae, then return to neutral."""
        self._mini.goto_target(
            head=create_head_pose(roll=15, z=10, degrees=True, mm=True),
            antennas=np.deg2rad([45, -45]),
            duration=1.5,
        )
        time.sleep(0.5)
        self._mini.goto_target(
            head=create_head_pose(),
            antennas=np.deg2rad([0, 0]),
            duration=1.0,
        )


if __name__ == "__main__":
    with ReachyRobot() as robot:
        robot.hello()
