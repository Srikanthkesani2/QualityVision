export const CAMERA_WIDTH = 64;
export const CAMERA_HEIGHT = 48;
export const CAMERA_INTERVAL_MS = 1000;
export const CAMERA_LIMIT = 20;

export function grayscale(pixels: Uint8ClampedArray) {
  const values = new Uint8Array(pixels.length / 4);
  for (let i = 0; i < values.length; i++) {
    const at = i * 4;
    values[i] = Math.round(0.299 * pixels[at]! + 0.587 * pixels[at + 1]! + 0.114 * pixels[at + 2]!);
  }
  return values;
}

export function laplacianVariance(values: Uint8Array) {
  let sum = 0,
    sumSquared = 0,
    count = 0;
  for (let y = 1; y < CAMERA_HEIGHT - 1; y++) {
    for (let x = 1; x < CAMERA_WIDTH - 1; x++) {
      const i = y * CAMERA_WIDTH + x;
      const laplacian =
        values[i - 1]! +
        values[i + 1]! +
        values[i - CAMERA_WIDTH]! +
        values[i + CAMERA_WIDTH]! -
        4 * values[i]!;
      sum += laplacian;
      sumSquared += laplacian * laplacian;
      count++;
    }
  }
  return sumSquared / count - (sum / count) ** 2;
}

export function distance(a: Uint8Array, b: Uint8Array) {
  let changed = 0,
    difference = 0;
  for (let i = 0; i < a.length; i++) {
    const delta = Math.abs(a[i]! - b[i]!);
    if (delta >= 24) changed++;
    difference += delta;
  }
  return { changed: changed / a.length, mean: difference / a.length };
}

function brightnessHash(values: Uint8Array) {
  const blocks = [];
  for (let blockY = 0; blockY < CAMERA_HEIGHT; blockY += 8) {
    for (let blockX = 0; blockX < CAMERA_WIDTH; blockX += 8) {
      let value = 0;
      for (let y = blockY; y < blockY + 8; y++)
        for (let x = blockX; x < blockX + 8; x++) value += values[y * CAMERA_WIDTH + x]!;
      blocks.push(value);
    }
  }
  const mean = blocks.reduce((total, value) => total + value, 0) / blocks.length;
  return blocks.map((value) => value >= mean);
}

export function automaticCapture(
  frame: Uint8Array,
  previous: Uint8Array | null,
  background: Uint8Array | null,
  recentlyCaptured: Uint8Array[],
) {
  if (!background) return "Set an empty background or capture manually";
  const change = distance(frame, background).changed;
  if (change < 0.08 || change > 0.85)
    return "Waiting for a visible foreground against the reference";
  if (laplacianVariance(frame) < 60) return "Waiting for a sharper image";
  if (!previous || distance(frame, previous).mean > 5)
    return "Waiting for the foreground to settle";
  const hash = brightnessHash(frame);
  if (
    recentlyCaptured.some(
      (old) =>
        distance(frame, old).mean < 4 &&
        brightnessHash(old).filter((bit, i) => bit !== hash[i]).length <= 4,
    )
  )
    return "Similar frame already captured";
  return null;
}
