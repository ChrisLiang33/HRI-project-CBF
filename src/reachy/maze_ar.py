"""The AR maze application: live camera view with a maze drawn on the floor in perspective.

Calibration: you click the 4 corners of a rectangle of known size lying on the floor, and the
maze is then fitted below the horizon. Keys: q quit, c recalibrate, n new maze, = / - cell size,
w / s tilt the head, h show horizon, p screenshot, f save the raw frame.

TODO (UX, not built yet):
 - On-screen prompt that says what to do next ("Click the CENTER of the sphero", then
   "Click its EDGE", then "Maze ready"), drawn on the video. Right now the instructions
   only appear in the terminal, and the diameter / maze size print there too.
 - A recalibrate button in the window (today it is the `c` key, which is easy to miss).
 - Stream the annotated video to a web page (e.g. a small Flask/FastAPI server serving MJPEG
   or WebRTC) so the view, prompts, calibration clicks, buttons and k slider all live in the
   browser instead of an OpenCV window. Clicks would be sent back to the server as pixel
   coordinates. This would also let participants and experimenters use separate views.
"""
import os
import time
from dataclasses import dataclass

import cv2
import numpy as np

from floor import FloorPlane, PerspectiveRenderer
from maze import Maze


@dataclass
class MazeARConfig:
    # flat maze used by ANCHOR mode
    cols: int = 10
    rows: int = 7
    cell: int = 40
    anchor: bool = False            # False: maze on the floor. True: stuck to ArUco marker 0
    alpha: float = 0.85
    sphero_mm: float = 73           # BOLT diameter
    cell_in_spheros: float = 2.5    # maze cell width as a multiple of the sphero's diameter (= / - keys adjust, 1.5-4)
    # Floor calibration: you click the 4 corners of a rectangle of known size lying on the floor.
    # ref_w_mm is its left-right size as the camera sees it, ref_d_mm its size away from the camera.
    # Tape a rectangle on the floor and put its size here. Bigger is more accurate: about 600 x 400 mm
    # is a good size, and US letter paper (279.4 x 215.9) is noticeably less reliable (see README).
    ref_w_mm: float = 600
    ref_d_mm: float = 400
    click_prompts: tuple = ("click the NEAR-LEFT corner of the floor rectangle",
                            "click the NEAR-RIGHT corner",
                            "click the FAR-RIGHT corner",
                            "click the FAR-LEFT corner")


class OverlayBlender:
    def __init__(self, alpha):
        self.alpha = alpha

    def blend(self, frame, layer):
        """Lay the coloured lines of `layer` over `frame`. Anti-aliased edge pixels (darker in the
        layer) get proportionally less weight, so they fade out instead of leaving dark halos."""
        mask = layer.any(axis=2)
        px = layer[mask].astype(np.float32)
        cov = px.max(axis=1, keepdims=True) / 255.0      # 0..1 coverage of each line pixel
        colour = px / cov                                # back to the full line colour
        a = self.alpha * cov
        out = frame.copy()
        out[mask] = (frame[mask] * (1 - a) + colour * a).astype(np.uint8)
        return out


class MarkerAnchor:
    """ANCHOR mode: a flat maze image warped onto ArUco marker 0."""

    SPAN = 6.0                                           # maze is 6 marker-widths wide

    def __init__(self, cols, rows, cell, blender, color=(0, 255, 0), thickness=3):
        aruco = cv2.aruco
        self.detector = aruco.ArucoDetector(
            aruco.getPredefinedDictionary(aruco.DICT_4X4_50), aruco.DetectorParameters())
        self.maze = Maze(cols, rows)
        self.cell, self.color, self.thickness = cell, color, thickness
        self.blender = blender
        self.image = self._render()

    def _render(self):
        cell = self.cell
        img = np.zeros((self.maze.rows * cell, self.maze.cols * cell, 3), np.uint8)
        for (c0, r0), (c1, r1) in self.maze.segments():
            cv2.line(img, (c0 * cell, r0 * cell), (c1 * cell, r1 * cell), self.color, self.thickness)
        return img

    def new_maze(self):
        self.maze.regenerate()
        self.image = self._render()

    def homography(self, frame):
        """Maze image px -> frame px, from ArUco marker 0 (None if not visible)."""
        maze_h, maze_w = self.image.shape[:2]
        corners, ids, _ = self.detector.detectMarkers(frame)
        if ids is None or 0 not in ids.flatten():
            return None
        c = corners[list(ids.flatten()).index(0)][0].astype(np.float32)   # TL,TR,BR,BL
        unit = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
        H_marker = cv2.getPerspectiveTransform(unit, c)  # marker units -> pixels
        k = self.SPAN / maze_w
        A = np.array([[k, 0, -self.SPAN / 2 + 0.5],
                      [0, k, -self.SPAN * maze_h / maze_w / 2 + 0.5],
                      [0, 0, 1]], np.float64)            # maze px -> marker units, centered on marker
        return H_marker @ A

    def overlay(self, frame):
        H = self.homography(frame)
        if H is None:
            return frame
        h, w = frame.shape[:2]
        return self.blender.blend(frame, cv2.warpPerspective(self.image, H, (w, h)))


class MazeARApp:
    WINDOW = "Reachy Maze AR"

    def __init__(self, camera, config=None):
        """camera: an opened Camera. If it has a head (the Reachy) the w / s keys tilt it; otherwise
        (a phone, a webcam) the camera has to be positioned by hand."""
        self.camera = camera
        self.head = camera.head
        self.cfg = config or MazeARConfig()
        self.blender = OverlayBlender(self.cfg.alpha)
        self.anchor = (MarkerAnchor(self.cfg.cols, self.cfg.rows, self.cfg.cell, self.blender)
                       if self.cfg.anchor else None)
        self.cell_in_spheros = self.cfg.cell_in_spheros
        self.show_horizon = False         # `h` key: draw the horizon and its no-go band
        self.shot_pending = False         # set by the `p` key; saves the next frame with the maze
        self.clicks = []                  # floor calibration: 4 corner clicks
        self.reset_floor()

    # ---------- state ----------
    def reset_floor(self):
        """Throw away the floor calibration and the maze (needed whenever the camera moves)."""
        self.floor = None                 # FloorPlane, from the 4 floor clicks
        self.renderer = None
        self.layout = None
        self.maze = None
        self.floor_end_y = None           # optional: ground y where the usable floor ends (wall)
        self.pending_limit = None         # pixel clicked after calibration, not yet applied
        self.clicks.clear()

    def build_floor_maze(self, frame_shape):
        """Fit the biggest maze below the horizon for the current cell size, then generate it."""
        h, w = frame_shape[:2]
        self.layout = self.floor.layout_maze(
            w, h, self.cell_in_spheros * self.cfg.sphero_mm, self.floor_end_y)
        self.maze = Maze(self.layout.cols, self.layout.rows) if self.layout else None
        if self.layout:
            print(f"floor maze {self.layout.cols}x{self.layout.rows}, cell {self.layout.cell_mm:.0f} mm "
                  f"(horizon at row {self.floor.horizon_y(w / 2):.0f} of {h})")
        else:
            print("no maze fits below the horizon at this cell size; try a smaller cell (-) or tilt the head down")

    # ---------- input ----------
    def _on_mouse(self, event, x, y, flags, param):
        if event != cv2.EVENT_LBUTTONDOWN or self.cfg.anchor:
            return
        if self.floor is None and len(self.clicks) < 4:
            self.clicks.append((x, y))
        elif self.floor is not None:                    # after calibrating: click where the floor ends
            self.pending_limit = (x, y)

    def _finish_calibration(self, raw):
        if len(self.clicks) == 4 and self.floor is None and not self.cfg.anchor:   # calibration complete
            floor = FloorPlane.from_clicks(self.clicks, self.cfg.ref_w_mm, self.cfg.ref_d_mm)
            if floor is None:
                print("those corners don't form a valid rectangle (order: near-left, near-right, "
                      "far-right, far-left). Try again.")
                self.clicks.clear()
            else:
                self.floor = floor
                self.renderer = PerspectiveRenderer(floor)
                self.clicks.clear()
                self.build_floor_maze(raw.shape)

    def _apply_floor_limit(self, raw):
        if self.pending_limit is None:                  # clicked where the floor meets the wall
            return
        y_end = self.floor.floor_point_from_pixel(self.pending_limit) if self.floor is not None else None
        if y_end is None:
            print("that point is above the horizon, so it is not floor. Click lower.")
        else:
            self.floor_end_y = y_end
            self.build_floor_maze(raw.shape)
        self.pending_limit = None

    def _handle_key(self, key, raw):
        anchor = self.cfg.anchor
        match chr(key):
            case "n":                                   # new random maze, same size
                if anchor:
                    self.anchor.new_maze()
                elif self.layout:
                    self.maze.regenerate()
            case "p":                                   # screenshot of the view with the maze overlaid
                self.shot_pending = True
            case "f":                                   # save the raw camera frame for debugging
                cv2.imwrite("snapshot.png", raw)
                print("saved snapshot.png")
            case "h" if not anchor:                     # show the horizon and its margin
                self.show_horizon = not self.show_horizon
            case "c" if not anchor:                     # throw away the calibration and click again
                self.reset_floor()
            case "=" if self.floor is not None:         # bigger cells
                self._resize_cells(0.25, raw)
            case "-" if self.floor is not None:         # smaller cells
                self._resize_cells(-0.25, raw)
            case "w":                                   # tilt the head up
                self._tilt_head(-1)
            case "s":                                   # tilt the head down
                self._tilt_head(1)

    def _resize_cells(self, step, raw):
        self.cell_in_spheros = float(np.clip(self.cell_in_spheros + step, 1.5, 4.0))
        self.build_floor_maze(raw.shape)

    def _tilt_head(self, direction):
        if self.head is None:
            print("no head to tilt with this camera: move the camera, then press c to recalibrate")
            return
        self.head.tilt(direction)
        print(f"pitch = {self.head.pitch}")
        if not self.cfg.anchor and self.floor is not None:   # the floor moved in the image: old calibration is wrong
            self.reset_floor()
            print("head moved: click the floor rectangle again")

    # ---------- drawing ----------
    def _draw_scene(self, frame):
        """Draw the maze / calibration clicks on `frame`. Returns (frame, status message)."""
        cfg = self.cfg
        if cfg.anchor:
            return self.anchor.overlay(frame), "anchored to marker 0"
        if self.floor is None:                          # ---- waiting for the 4 floor clicks ----
            for i, p in enumerate(self.clicks):
                cv2.circle(frame, p, 5, (0, 0, 255), -1)
                cv2.putText(frame, str(i + 1), (p[0] + 8, p[1] - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            return frame, (f"{cfg.ref_w_mm:.0f}x{cfg.ref_d_mm:.0f} mm rectangle on the floor: "
                           f"{cfg.click_prompts[len(self.clicks)]} ({len(self.clicks)}/4)")
        # ---- calibrated: maze lies on the floor ----
        if self.layout:
            frame = self.blender.blend(frame, self.renderer.render(frame.shape, self.maze, self.layout))
            msg = (f"cell {self.cell_in_spheros:.1f}x sphero ({self.layout.cols}x{self.layout.rows}) "
                   f"| c = recalibrate | click where the floor ends to cap the maze")
        else:
            msg = "maze does not fit below the horizon: press - for smaller cells"
        if self.show_horizon:
            self.renderer.draw_horizon(frame)
        return frame, msg

    def _save_screenshot(self, frame):
        os.makedirs("screenshots", exist_ok=True)
        shot_path = time.strftime("screenshots/maze_%Y%m%d_%H%M%S.png")
        cv2.imwrite(shot_path, frame)
        print(f"saved {shot_path}")

    # ---------- main loop ----------
    def run(self):
        if self.head is not None:
            self.head.set_pitch(duration=1.5)
        cv2.namedWindow(self.WINDOW)
        cv2.setMouseCallback(self.WINDOW, self._on_mouse)
        try:
            while True:
                frame = self.camera.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                raw = frame                             # detect on the frame WITHOUT the maze drawn on it
                frame = raw.copy()                      # get_frame() is read-only; draw on a copy
                frame, msg = self._draw_scene(frame)
                if self.shot_pending:                   # save the view with the maze but without the status text
                    self._save_screenshot(frame)
                    self.shot_pending = False
                cv2.putText(frame, msg, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                cv2.imshow(self.WINDOW, frame)

                key = cv2.waitKey(5) & 0xFF
                if key == ord("q"):
                    break
                self._finish_calibration(raw)
                self._apply_floor_limit(raw)
                self._handle_key(key, raw)
        finally:
            cv2.destroyAllWindows()
