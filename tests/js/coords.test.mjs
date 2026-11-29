import { test } from "node:test";
import assert from "node:assert/strict";
import { containRect, displayToFrame } from "../../webui/static/coords.js";

const frame = { width: 1920, height: 1080 };

test("exact fit", () => {
  const box = { width: 960, height: 540 };
  assert.deepEqual(displayToFrame(480, 270, box, frame), { x: 960, y: 540 });
  assert.deepEqual(displayToFrame(0, 0, box, frame), { x: 0, y: 0 });
});

test("letterboxed: bars above and below", () => {
  const box = { width: 960, height: 740 }; // image 960x540, 100 px bars
  assert.equal(containRect(box, frame).oy, 100);
  assert.deepEqual(displayToFrame(480, 370, box, frame), { x: 960, y: 540 });
  assert.equal(displayToFrame(480, 50, box, frame), null);
  assert.equal(displayToFrame(480, 690, box, frame), null);
});

test("pillarboxed: bars left and right", () => {
  const box = { width: 1200, height: 540 }; // image 960x540, 120 px bars
  assert.deepEqual(displayToFrame(360, 135, box, frame), { x: 480, y: 270 });
  assert.equal(displayToFrame(60, 270, box, frame), null);
  assert.equal(displayToFrame(1150, 270, box, frame), null);
});
