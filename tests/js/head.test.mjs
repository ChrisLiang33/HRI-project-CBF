import { test } from "node:test";
import assert from "node:assert/strict";
import { headTransform, PITCH_LIMIT } from "../../webui/static/head.js";

test("pitch 0 is neutral", () => {
  const t = headTransform({ pitch: 0 });
  assert.equal(t.rotateDeg, 0);
  assert.equal(t.css, "rotate(0deg)");
});

test("positive pitch rotates forward/down by the same angle (clockwise, head faces right)", () => {
  assert.equal(headTransform({ pitch: 20 }).rotateDeg, 20);
  assert.equal(headTransform({ pitch: 20 }).css, "rotate(20deg)");
  assert.equal(headTransform({ pitch: -12 }).rotateDeg, -12);
});

test("clamped to ±35", () => {
  assert.equal(PITCH_LIMIT, 35);
  assert.equal(headTransform({ pitch: 50 }).rotateDeg, 35);
  assert.equal(headTransform({ pitch: -90 }).rotateDeg, -35);
  assert.equal(headTransform({ pitch: 35 }).rotateDeg, 35);
});

test("yaw is accepted and ignored", () => {
  assert.deepEqual(headTransform({ pitch: 10, yaw: 45 }), headTransform({ pitch: 10 }));
  assert.equal(headTransform({ yaw: 30 }).rotateDeg, 0);
  assert.equal(headTransform().rotateDeg, 0);
});
