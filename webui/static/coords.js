// Map between screen pixels on the img and camera-frame pixels.

// Where the frame is drawn inside a box: its scale and the size of the side bars.
export function containRect(box, frame) {
  const scale = Math.min(box.width / frame.width, box.height / frame.height);
  return { scale, ox: (box.width - frame.width * scale) / 2, oy: (box.height - frame.height * scale) / 2 };
}

// A click at (px, py) inside the box -> frame pixel, or null if it hit the black bars.
export function displayToFrame(px, py, box, frame) {
  const r = containRect(box, frame);
  const x = (px - r.ox) / r.scale;
  const y = (py - r.oy) / r.scale;
  if (!(x >= 0 && y >= 0 && x < frame.width && y < frame.height)) return null;
  return { x, y };
}
