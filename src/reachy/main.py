"""Starts the Reachy AR maze: python src/reachy/main.py (or `python main.py reachy` from the root).

Needs the Reachy daemon running first.
"""
from camera import CameraExposure
from maze_ar import MazeARApp, MazeARConfig
from robot import ReachyRobot


def main():
    CameraExposure().enable()
    with ReachyRobot(media_backend="default") as robot:
        MazeARApp(robot, MazeARConfig()).run()


if __name__ == "__main__":
    main()
