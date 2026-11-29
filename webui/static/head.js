export const PITCH_LIMIT = 35;

export function headTransform({ pitch = 0, yaw = 0 } = {}) {
  const rotateDeg = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, pitch)) + 0; // + 0 turns -0 into 0
  return { rotateDeg, css: `rotate(${rotateDeg}deg)` };
}
