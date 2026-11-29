// Drawing the maze: green over the video, and dark on the small top-down map.
import { containRect } from "./coords.js";

// Wall thickness in frame pixels.
export function lineWidth(cellPx) {
  return Math.max(2, Math.floor(cellPx / 40));
}

export function mazeSegments(maze) {
  const [ox, oy] = maze.origin;
  const s = maze.cell_px;
  const segs = [];
  maze.walls.h.forEach((row, r) => row.forEach((wall, c) => {
    if (wall) segs.push([ox + c * s, oy + r * s, ox + (c + 1) * s, oy + r * s]);
  }));
  maze.walls.v.forEach((row, r) => row.forEach((wall, c) => {
    if (wall) segs.push([ox + c * s, oy + r * s, ox + c * s, oy + (r + 1) * s]);
  }));
  return segs;
}

function drawWalls(ctx, maze, color, width) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.lineCap = "square";
  ctx.beginPath();
  for (const [x1, y1, x2, y2] of mazeSegments(maze)) {
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
  }
  ctx.stroke();
}

export function drawOverlay(canvas, state) {
  const dpr = window.devicePixelRatio || 1;
  const box = { width: canvas.clientWidth, height: canvas.clientHeight };
  canvas.width = box.width * dpr;
  canvas.height = box.height * dpr;
  const ctx = canvas.getContext("2d");
  const r = containRect(box, state.frame);
  ctx.setTransform(dpr * r.scale, 0, 0, dpr * r.scale, dpr * r.ox, dpr * r.oy); // draw in frame pixels

  if (state.maze) drawWalls(ctx, state.maze, "#0f0", Math.max(lineWidth(state.maze.cell_px), 2 / r.scale));

  const cal = state.calibration;
  if (cal.phase === "WAIT_EDGE") {
    ctx.strokeStyle = "#ff40a0";
    ctx.lineWidth = 2 / r.scale;
    ctx.beginPath();
    ctx.arc(cal.center[0], cal.center[1], 8 / r.scale, 0, 2 * Math.PI);
    ctx.stroke();
  }
}

// The small map: the same walls, scaled to fit the canvas.
export function drawMinimap(canvas, state) {
  const ctx = canvas.getContext("2d");
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const m = state.maze;
  if (!m) return;
  const w = m.cols * m.cell_px, h = m.rows * m.cell_px;
  const s = Math.min((canvas.width - 16) / w, (canvas.height - 16) / h);
  ctx.setTransform(s, 0, 0, s, (canvas.width - w * s) / 2 - m.origin[0] * s, (canvas.height - h * s) / 2 - m.origin[1] * s);
  drawWalls(ctx, m, "#222", 2 / s);
}
