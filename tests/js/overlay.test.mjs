import { test } from "node:test";
import assert from "node:assert/strict";
import { gridSegments } from "../../webui/static/overlay.js";

// A 3x3 perfect maze, entrance top-left, exit bottom-right:
//  +  +--+--+
//  |        |
//  +--+--+  +
//  |        |
//  +  +--+--+
//  |        |
//  +--+--+  +
const T = true, F = false;
const maze = {
  cols: 3, rows: 3,
  walls: {
    h: [[F, T, T], [T, T, F], [F, T, T], [T, T, F]],
    v: [[T, F, F, T], [T, F, F, T], [T, F, F, T]],
  },
};

test("one segment per wall: 8 horizontal + 6 vertical", () => {
  assert.equal(gridSegments(maze).length, 14);
});

test("segments are in cell units, row 0 on top", () => {
  const segs = gridSegments(maze).map((s) => s.join());
  assert.equal(segs[0], "1,0,2,0");            // first far wall after the entrance gap
  assert.ok(segs.includes("3,0,3,1"));          // right border, first row
  assert.ok(!segs.includes("0,0,1,0"));         // the entrance
  assert.ok(!segs.includes("2,3,3,3"));         // the exit
});
