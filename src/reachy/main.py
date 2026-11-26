"""Starts the AR maze: python src/reachy/main.py [--camera SOURCE]
(or `python main.py reachy [--camera SOURCE]` from the root).

--camera reachy   (default) the Reachy Mini: needs its daemon running, the reachy-mini package
                  and uvc-util.
--camera iphone   an iPhone plugged into this Mac with a USB cable (Continuity Camera). Refuses to
                  start unless the phone is connected by cable. Needs none of the Reachy software.
--camera 0        any webcam by index. Try --list-cameras to see which indexes open.
"""
import argparse

from camera import CameraExposure, IPhoneCamera, WebcamSource
from maze_ar import MazeARApp, MazeARConfig


def parse_args():
    parser = argparse.ArgumentParser(description="AR maze on the floor, from the Reachy or a phone camera.")
    parser.add_argument("--camera", default="reachy",
                        help="reachy (default), iphone (USB cable), or a webcam index like 0")
    parser.add_argument("--list-cameras", action="store_true",
                        help="list the webcam indexes that open, then exit")
    args = parser.parse_args()
    if args.camera not in ("reachy", "iphone") and not args.camera.isdigit():
        parser.error(f"--camera must be reachy, iphone or a webcam index like 0, not {args.camera!r}")
    return args


def main():
    args = parse_args()
    if args.list_cameras:
        cams = WebcamSource.list_indices()
        for index, (w, h) in cams:
            print(f"camera {index}: {w}x{h}")
        if not cams:
            print("no cameras found (does Terminal have camera permission?)")
        return
    config = MazeARConfig()
    if args.camera == "reachy":
        from robot import ReachyRobot           # only the Reachy needs the reachy-mini package
        CameraExposure().enable()
        with ReachyRobot(media_backend="default") as robot:
            MazeARApp(robot, robot, config).run()
    else:
        if args.camera == "iphone":
            source, name = IPhoneCamera.find()
            print(f"Using {name} (camera index {source})")
        else:
            source = int(args.camera)
        with WebcamSource(source) as camera:
            MazeARApp(camera, None, config).run()


if __name__ == "__main__":
    main()
