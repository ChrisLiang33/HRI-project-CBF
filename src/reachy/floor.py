"""Ground-plane geometry for drawing the maze in perspective on the floor.

No robot or camera imports, so it can be tested on its own (see check_perspective.py).

Ground coordinates are millimetres on the floor: x = left-to-right as the camera sees it,
y = distance away from the camera. H maps ground (x, y, 1) -> image pixels (homogeneous).
"""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class MazeLayout:
    """Where a maze of cols x rows cells sits on the floor. origin = ground position of the
    near-left corner (mm)."""
    cols: int
    rows: int
    cell_mm: float
    origin: tuple


class FloorPlane:
    FRAME_MARGIN = 0.03        # maze corners stay this fraction of the frame height inside the frame
    HORIZON_MARGIN = 0.05      # ... and at least this fraction of the frame height below the horizon
    NEAR_EDGE_FRAC = 0.95      # near edge of the maze sits this far down the frame (0 = top, 1 = bottom)
    MIN_FAR_CELL_PX = 16       # the farthest row of cells must still be at least this tall on screen
    ASPECT_RANGE = (0.5, 2.0)  # allowed rows / cols, so the maze doesn't become a long thin strip
    MIN_CELLS, MAX_CELLS = 3, 30

    def __init__(self, H, ref_center_mm, aspect_range=None, min_far_cell_px=None, max_cells=None):
        """H: ground (mm) -> image px. ref_center_mm: a ground point known to be floor.
        The last three override the layout limits above for this plane (tests use this)."""
        self.H = H
        self.ref_center_mm = ref_center_mm
        self.aspect_range = self.ASPECT_RANGE if aspect_range is None else aspect_range
        self.min_far_cell_px = self.MIN_FAR_CELL_PX if min_far_cell_px is None else min_far_cell_px
        self.max_cells = self.MAX_CELLS if max_cells is None else max_cells
        self._H_inv = np.linalg.inv(H)
        self._horizon = self._H_inv.T @ np.array([0.0, 0.0, 1.0])
        px, _ = self.project([ref_center_mm])
        self._floor_sign = 1.0 if self._horizon @ [px[0, 0], px[0, 1], 1.0] >= 0 else -1.0

    @classmethod
    def from_clicks(cls, clicks, ref_w_mm, ref_d_mm, **limits):
        """FloorPlane from 4 clicks on a floor rectangle of known size, or None if the clicks
        make no sense.

        Click order: near-left, near-right, far-right, far-left (as seen in the image).
        ref_w_mm is the rectangle's left-right size, ref_d_mm its size away from the camera.
        """
        pts = np.float32(clicks)
        if pts.shape != (4, 2):
            return None
        for i in range(4):                                # must be convex, in the order above
            a, b, c = pts[i], pts[(i + 1) % 4], pts[(i + 2) % 4]
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) >= 0:
                return None
        ground = np.float32([[0, 0], [ref_w_mm, 0], [ref_w_mm, ref_d_mm], [0, ref_d_mm]])
        H = cv2.getPerspectiveTransform(ground, pts).astype(np.float64)
        if (H @ [ref_w_mm / 2, ref_d_mm / 2, 1])[2] < 0:  # keep w > 0 for points in front of the camera
            H = -H
        return cls(H, (ref_w_mm / 2, ref_d_mm / 2), **limits)

    # ---------- projection ----------
    def project(self, pts_mm):
        """Ground points (N, 2) in mm -> (pixels (N, 2), homogeneous w (N,)). w <= 0 means behind the camera."""
        p = np.asarray(pts_mm, np.float64).reshape(-1, 2)
        q = (self.H @ np.column_stack([p, np.ones(len(p))]).T).T
        w = q[:, 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            px = q[:, :2] / w[:, None]
        return px, w

    def to_ground(self, px):
        """Image pixel (x, y) -> ground point (x_mm, y_mm)."""
        g = self._H_inv @ [px[0], px[1], 1.0]
        return g[:2] / g[2]

    # ---------- horizon ----------
    def horizon_line(self):
        """Image line (a, b, c), a*x + b*y + c = 0: where the floor plane meets infinity."""
        return self._horizon

    def horizon_y(self, x):
        """Pixel row of the horizon at image column x (None if the horizon is vertical)."""
        a, b, c = self._horizon
        return None if abs(b) < 1e-12 else -(a * x + c) / b

    def points_on_screen_floor(self, pts_mm, fw, fh):
        """True if every ground point is in front of the camera, inside the frame (with margin)
        and below the horizon (with margin)."""
        px, w = self.project(pts_mm)
        if np.any(w <= 1e-9) or not np.all(np.isfinite(px)):
            return False
        mx = self.FRAME_MARGIN * fh
        if np.any(px[:, 0] < mx) or np.any(px[:, 0] > fw - mx):
            return False
        if np.any(px[:, 1] < mx) or np.any(px[:, 1] > fh - mx):
            return False
        a, b, c = self._horizon
        dist = self._floor_sign * (a * px[:, 0] + b * px[:, 1] + c) / np.hypot(a, b)   # px below the horizon
        return bool(np.all(dist >= self.HORIZON_MARGIN * fh))

    # ---------- layout ----------
    def floor_point_from_pixel(self, px, min_below_px=2.0):
        """Ground y (mm, away from camera) of the floor point under image pixel px, or None if the
        pixel is not on the floor side of the horizon (e.g. it was clicked on the wall)."""
        a, b, c = self._horizon
        dist = self._floor_sign * (a * px[0] + b * px[1] + c) / np.hypot(a, b)
        return float(self.to_ground(px)[1]) if dist >= min_below_px else None

    def layout_maze(self, fw, fh, cell_mm, y_max_mm=None):
        """Biggest maze that fits on the visible floor, below the horizon.

        The near edge sits near the bottom of the frame and the maze is centred left-right on the
        camera's view. y_max_mm, if given, is the farthest the maze may reach (e.g. where the floor
        ends at a wall, from floor_point_from_pixel). Returns a MazeLayout, or None if not even a
        MIN_CELLS x MIN_CELLS maze fits.
        """
        x_c, y_near = self.to_ground((fw / 2, self.NEAR_EDGE_FRAC * fh))
        best = None
        for rows in range(self.MIN_CELLS, self.max_cells + 1):
            for cols in range(self.MIN_CELLS, self.max_cells + 1):
                if not self.aspect_range[0] <= rows / cols <= self.aspect_range[1]:
                    continue
                if best and rows * cols <= best.cols * best.rows:
                    continue
                if y_max_mm is not None and y_near + rows * cell_mm > y_max_mm:
                    continue
                x0 = x_c - cols * cell_mm / 2
                w_mm, d_mm = cols * cell_mm, rows * cell_mm
                corners = [(x0, y_near), (x0 + w_mm, y_near),
                           (x0 + w_mm, y_near + d_mm), (x0, y_near + d_mm)]
                if not self.points_on_screen_floor(corners, fw, fh):
                    continue
                far_row, _ = self.project([(x_c, y_near + d_mm), (x_c, y_near + d_mm - cell_mm)])
                if np.linalg.norm(far_row[0] - far_row[1]) < self.min_far_cell_px:
                    continue
                best = MazeLayout(cols, rows, cell_mm, (x0, y_near))
        return best


class PerspectiveRenderer:
    """Draws a maze on a FloorPlane as floor lines seen through the camera."""

    def __init__(self, floor, color=(0, 255, 0), wall_frac=0.06):
        self.floor = floor
        self.color = color
        self.wall_frac = wall_frac

    def render(self, shape, maze, layout):
        """Draw the maze walls as floor lines on a black layer of the given shape.

        Wall endpoints are projected one by one (straight lines on the floor stay straight in the
        image), so nothing is resampled and distant walls stay thin instead of smearing. Row 0 of
        the maze is the far side; the exit row is nearest the camera.
        """
        cols, rows, cell = layout.cols, layout.rows, layout.cell_mm
        x0, y0 = layout.origin
        d_mm = rows * cell

        def ground(c, r):
            return (x0 + c * cell, y0 + d_mm - r * cell)

        segs = maze.segments()
        ends = np.array([[ground(*a), ground(*b)] for a, b in segs], np.float64).reshape(-1, 2)
        px, _ = self.floor.project(ends)
        # pixels per mm at each wall's midpoint, so near walls are thick and far walls thin
        mids = ends.reshape(-1, 2, 2).mean(axis=1)
        p0, _ = self.floor.project(mids)
        p1, _ = self.floor.project(mids + [cell / 4, 0])
        ppm = np.linalg.norm(p1 - p0, axis=1) / (cell / 4)

        layer = np.zeros(shape, np.uint8)
        for i in range(len(segs)):
            a, b = px[2 * i], px[2 * i + 1]
            t = max(2, int(round(self.wall_frac * cell * ppm[i])))
            cv2.line(layer, (int(round(a[0])), int(round(a[1]))),
                     (int(round(b[0])), int(round(b[1]))), self.color, t, cv2.LINE_AA)
        return layer

    def draw_horizon(self, frame):
        """Debug aid: the horizon (red) and the no-go band just below it (yellow)."""
        h, w = frame.shape[:2]
        for off, col in ((0, (0, 0, 255)), (FloorPlane.HORIZON_MARGIN * h, (0, 255, 255))):
            y0, y1 = self.floor.horizon_y(0), self.floor.horizon_y(w)
            if y0 is None:
                return
            cv2.line(frame, (0, int(y0 + off)), (w, int(y1 + off)), col, 1, cv2.LINE_AA)
