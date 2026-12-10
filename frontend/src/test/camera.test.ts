import { describe, expect, it } from "vitest";
import {
  automaticCapture,
  CAMERA_HEIGHT,
  CAMERA_WIDTH,
  distance,
  grayscale,
  laplacianVariance,
} from "@/lib/camera";

const empty = new Uint8Array(CAMERA_WIDTH * CAMERA_HEIGHT).fill(28);

function object(offset = 0) {
  const frame = empty.slice();
  for (let y = 8; y < 38; y++)
    for (let x = 8 + offset; x < 40 + offset; x++)
      frame[y * CAMERA_WIDTH + x] = (x + y) % 2 ? 230 : 110;
  return frame;
}

describe("camera selection", () => {
  it("requires a reference and waits for a visible foreground", () => {
    expect(automaticCapture(empty, null, null, [])).toMatch(/background/);
    expect(automaticCapture(empty, empty, empty, [])).toMatch(/foreground/);
  });

  it("rejects blur and motion before accepting a sharp stable scene", () => {
    const blur = new Uint8Array(CAMERA_WIDTH * CAMERA_HEIGHT).fill(28);
    for (let y = 0; y < CAMERA_HEIGHT; y++)
      for (let x = 0; x < CAMERA_WIDTH; x++) blur[y * CAMERA_WIDTH + x] = 20 + x;
    expect(laplacianVariance(blur)).toBe(0);
    expect(automaticCapture(blur, blur, empty, [])).toMatch(/sharper/);
    expect(automaticCapture(object(), object(14), empty, [])).toMatch(/settle/);
    expect(automaticCapture(object(), object(), empty, [])).toBeNull();
  });

  it("avoids submitting a nearly identical frame twice", () => {
    const changed = object();
    changed[1] = 32;
    expect(distance(changed, object()).mean).toBeLessThan(0.01);
    expect(automaticCapture(changed, changed, empty, [object()])).toMatch(/Similar frame/);
    expect(grayscale(new Uint8ClampedArray([255, 255, 255, 255]))[0]).toBe(255);
  });
});
