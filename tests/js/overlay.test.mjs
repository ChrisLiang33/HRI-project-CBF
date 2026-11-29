import { test } from "node:test";
import assert from "node:assert/strict";
import { lineWidth, mazeSegments } from "../../webui/static/overlay.js";

// A 3x3 perfect maze, cell 100, origin (10, 20):
//  +--+--+--+
//  |        |
//  +--+--+  +
//  |        |
//  +  +--+--+
//  |        |
//  +--+--+--+
const T = true, F = false;
const maze = {
  cols: 3, rows: 3, cell_px: 100, origin: [10, 20],
  walls: {
    h: [[T, T, T], [T, T, F], [F, T, T], [T, T, T]],
    v: [[T, F, F, T], [T, F, F, T], [T, F, F, T]],
  },
};

test("one segment per wall: 10 horizontal + 6 vertical", () => {
  assert.equal(mazeSegments(maze).length, 16);
});

test("segments are in frame pixels", () => {
  const segs = mazeSegments(maze).map((s) => s.join());
  assert.equal(segs[0], "10,20,110,20");          // top wall of the top-left cell
  assert.ok(segs.includes("310,20,310,120"));      // right border, first row
  assert.ok(!segs.includes("210,120,310,120"));    // the gap at h[1][2]
});

test("line width matches the server's rule", () => {
  assert.equal(lineWidth(160), 4);
  assert.equal(lineWidth(30), 2);
});
