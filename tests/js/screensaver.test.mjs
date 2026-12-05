// Tests for the screensaver's bounce logic (site/screensaver.js, bounceStep).
// Run: node --test "tests/js/*.test.mjs"   (CI runs it too; no packages needed)
//
// The page script is loaded into a bare sandbox with an empty `window`. Only
// its pure helper runs; the screensaver itself needs a page and isn't started.

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../../site/screensaver.js", import.meta.url), "utf8");
const sandbox = { window: {} };
vm.runInNewContext(source, sandbox);
const bounceStep = sandbox.window.SR_LIB.bounceStep;

const SLOP = 6;
const FRAME = 1 / 60;

/** Run frames until `frames` pass; return how many corner hits were counted. */
function run(s, frames, maxX, maxY) {
  let corners = 0, bounces = 0;
  for (let i = 0; i < frames; i++) {
    const hit = bounceStep(s, FRAME, maxX, maxY, SLOP);
    if (hit.corner) corners++;
    if (hit.bounced) bounces++;
  }
  return { corners, bounces };
}

test("a corner reached a few frames apart counts once, not twice", () => {
  // Heading for the top-left corner; y reaches its wall about 3 px after x does.
  const s = { x: 20, y: 23, vx: -130, vy: -130, armed: true };
  const { corners, bounces } = run(s, 30, 500, 400);
  assert.equal(bounces, 2);
  assert.equal(corners, 1);
});

test("both walls in the same frame counts once", () => {
  const s = { x: 10, y: 10, vx: -130, vy: -130, armed: true };
  assert.equal(run(s, 30, 500, 400).corners, 1);
});

test("an ordinary wall bounce is not a corner", () => {
  const s = { x: 250, y: 10, vx: 130, vy: -130, armed: true };
  const { corners, bounces } = run(s, 10, 500, 400);
  assert.equal(bounces, 1);
  assert.equal(corners, 0);
});

test("the next corner counts again after leaving the first", () => {
  // Square box, starting on the diagonal: it goes corner to corner.
  const s = { x: 100, y: 100, vx: 130, vy: 130, armed: true };
  const frames = Math.ceil((2 * 300) / 130 / FRAME) + 5; // there and back
  assert.equal(run(s, frames, 300, 300).corners, 2);
});

test("a window smaller than the logo doesn't bounce every frame", () => {
  const s = { x: 0, y: 0, vx: 130, vy: 130, armed: true };
  const { corners, bounces } = run(s, 120, -50, -20);
  assert.equal(bounces, 0);
  assert.equal(corners, 0);
});

test("one cramped axis still lets the other bounce, without corners", () => {
  const s = { x: 0, y: 200, vx: 130, vy: 130, armed: true };
  const { corners, bounces } = run(s, 120, 0, 400);
  assert.equal(bounces, 1);
  assert.equal(corners, 0);
});
