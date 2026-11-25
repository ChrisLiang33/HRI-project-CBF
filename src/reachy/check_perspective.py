"""Hardware-free check of floor.py.

Builds a fake camera (known height, pitch, focal length), "clicks" a floor rectangle through it,
and checks that the maze layout keeps every corner on screen and below the horizon.
Usage: python check_perspective.py [output_dir]      (writes check_*.png there)
"""
import math
import os
import sys

import cv2
import numpy as np

from floor import FloorPlane, PerspectiveRenderer
from maze import Maze

FW, FH = 1920, 1080
REF_W, REF_D = 279.4, 215.9           # US letter, landscape
SPHERO_MM = 73


class FakeCamera:
    """A camera `height_mm` up, looking down by pitch_deg, with focal length f (pixels)."""

    def __init__(self, pitch_deg, height_mm, f):
        self.pitch_deg, self.height_mm, self.f = pitch_deg, height_mm, f

    def homography(self):
        """True ground->image homography."""
        t = math.radians(self.pitch_deg)
        s, c = math.sin(t), math.cos(t)
        cx, cy = FW / 2, FH / 2
        f, height_mm = self.f, self.height_mm
        return np.array([[f, cx * c, cx * s * height_mm],
                         [0, f * -s + cy * c, f * c * height_mm + cy * s * height_mm],
                         [0, c, s * height_mm]], np.float64)

    def simulated_clicks(self, y_ref, noise_px, rng):
        """Where a person would click the 4 corners of a letter sheet lying y_ref mm out, centred."""
        x0 = -REF_W / 2
        corners = [(x0, y_ref), (x0 + REF_W, y_ref), (x0 + REF_W, y_ref + REF_D), (x0, y_ref + REF_D)]
        px, _ = FloorPlane(self.homography(), (0, y_ref)).project(corners)
        return px + rng.normal(0, noise_px, px.shape)


class PerspectiveCheck:
    # (name, pitch deg, height mm, focal px, k, ref-sheet distance mm, click noise px)
    CASES = [("base", 26, 610, 1000, 2.5, 900, 1.0),
             ("wide_lens", 26, 610, 700, 2.5, 900, 1.0),
             ("shallow_pitch", 15, 610, 1000, 2.5, 1100, 1.0),
             ("tiny_cells_k1.5", 26, 610, 1000, 1.5, 900, 1.0),
             ("huge_cells_k4", 26, 610, 1000, 4.0, 900, 1.0),
             # horizon is the only limit: mid-frame horizon, aspect / grid caps lifted
             ("horizon_binds", 5, 610, 1000, 2.5, 1100, 0.3),
             # the floor ends at a wall at row 400, well below the horizon
             ("wall_limit", 26, 610, 1000, 2.5, 900, 1.0)]
    OPTIONS = {"horizon_binds": dict(relax=True), "wall_limit": dict(wall_row=400)}

    def __init__(self, out_dir):
        self.out_dir = out_dir
        self.bg = np.full((FH, FW, 3), 90, np.uint8)

    def run_case(self, name, pitch, height, f, k, y_ref, noise, relax=False, wall_row=None):
        """relax: drop the aspect / far-cell / grid-size limits so the horizon is the only limit.
        wall_row: pretend the floor ends at this image row (a wall), as if the user clicked there."""
        limits = dict(aspect_range=(0.01, 100.0), min_far_cell_px=0, max_cells=80) if relax else {}
        rng = np.random.default_rng(0)
        camera = FakeCamera(pitch, height, f)
        H_true = camera.homography()
        clicks = camera.simulated_clicks(y_ref, noise, rng)
        floor = FloorPlane.from_clicks(clicks, REF_W, REF_D, **limits)
        assert floor is not None, f"{name}: clicks rejected"
        y_max = None
        if wall_row is not None:
            y_max = floor.floor_point_from_pixel((FW / 2, wall_row))
            assert y_max is not None, f"{name}: wall click rejected"
        lay = floor.layout_maze(FW, FH, k * SPHERO_MM, y_max)
        hy_true = FloorPlane(H_true, (REF_W / 2, REF_D / 2)).horizon_y(FW / 2)
        hy_est = floor.horizon_y(FW / 2)
        if lay is None:
            print(f"{name}: no layout fits (true horizon row {hy_true:.0f})")
            return False
        # The lines are drawn at floor.project(corners), so those are the pixels that must stay below
        # the TRUE horizon (the estimated one only decides where the maze is allowed to go).
        cols, rows, cell = lay.cols, lay.rows, lay.cell_mm
        x0, y0 = lay.origin
        corners = [(x0, y0), (x0 + cols * cell, y0), (x0 + cols * cell, y0 + rows * cell), (x0, y0 + rows * cell)]
        px, w = floor.project(corners)
        top = px[:, 1].min()
        ok = bool(np.all(w > 0) and top > hy_true)
        # the horizon clamp must be what stops the maze (within ~2 far cells), not something else
        slack = top - (hy_est + FloorPlane.HORIZON_MARGIN * FH)
        far = floor.project([(0, y0 + rows * cell), (0, y0 + (rows - 1) * cell)])[0]
        far_cell_px = np.linalg.norm(far[0] - far[1])
        note = ""
        if relax:
            bound = slack <= 2 * far_cell_px
            ok = ok and bool(bound)
            note = f", {slack:.0f}px above-margin slack (<= 2 far cells = {2 * far_cell_px:.0f}px: {bound})"
        if wall_row is not None:
            ok = ok and bool(top >= wall_row)
            note = f", wall at row {wall_row}"
        maze = Maze(cols, rows, seed=1)
        layer = PerspectiveRenderer(floor).render((FH, FW, 3), maze, lay)
        img = self.bg.copy()
        mask = layer.any(axis=2)
        img[mask] = cv2.addWeighted(self.bg, 0.15, layer, 0.85, 0)[mask]
        cv2.line(img, (0, int(hy_true)), (FW, int(hy_true)), (0, 0, 255), 2)      # true horizon
        if wall_row is not None:
            cv2.line(img, (0, wall_row), (FW, wall_row), (255, 128, 0), 2)
        cv2.putText(img, f"{name}: {cols}x{rows}, top corner row {top:.0f}, true horizon row {hy_true:.0f}",
                    (20, FH - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        cv2.imwrite(os.path.join(self.out_dir, f"check_{name}.png"), img)
        print(f"{name}: {cols}x{rows} maze, topmost drawn corner row {top:.0f} vs true horizon row "
              f"{hy_true:.0f}{note} -> {'OK' if ok else 'FAIL'}")
        return ok

    def run_all(self):
        return all([self.run_case(*c, **self.OPTIONS.get(c[0], {})) for c in self.CASES])


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    sys.exit(0 if PerspectiveCheck(out).run_all() else 1)
