import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import ts from "typescript";

const directory = await mkdtemp(join(tmpdir(), "draft-replay-"));
const output = ts.transpileModule(
  await readFile(
    new URL("../src/simulation/replay.ts", import.meta.url),
    "utf8",
  ),
  {
    compilerOptions: {
      target: ts.ScriptTarget.ES2022,
      module: ts.ModuleKind.ESNext,
    },
  },
).outputText;
await writeFile(join(directory, "replay.mjs"), output);
const { ReplayBuffer } = await import(
  pathToFileURL(join(directory, "replay.mjs")).href
);
await rm(directory, { recursive: true });

function frame(t) {
  return {
    t,
    minute: 1,
    period: "first_half",
    ball: [10 + t * 3, 32],
    ball_velocity: [3, 0],
    owner: "p",
    restart: null,
    actors: { p: [10 + t * 3, 32, 3, 0, "DRIBBLING", 0] },
  };
}
const snapshots = Array.from({ length: 41 }, (_, i) => frame(i / 10));

test("normal playback displays every game second at 30, 60 and 120 FPS", () => {
  for (const fps of [30, 60, 120]) {
    const buffer = new ReplayBuffer();
    buffer.push(
      Array.from({ length: 61 }, (_, i) => ({
        ...frame(i / 10),
        clock_seconds: i,
      })),
    );
    const seen = new Set([0]);
    for (let i = 0; i < fps * 2; i++) {
      const pose = buffer.advance(1 / fps, 3);
      seen.add(Math.floor(pose.clockSeconds + 1e-6));
    }
    assert.deepEqual(
      [...seen],
      Array.from({ length: 61 }, (_, i) => i),
    );
  }
});

test("live buffer absorbs delayed packets without stopping every second", () => {
  const buffer = new ReplayBuffer(0.35);
  buffer.push(snapshots.slice(0, 21));
  let previous = null,
    stalls = 0;
  for (let i = 0; i < 600; i++) {
    const wall = i / 60;
    for (let batch = 1; batch < 10; batch++) {
      const arrival = batch + 0.08 + (batch % 2) * 0.04;
      if (wall >= arrival && wall - 1 / 60 < arrival)
        buffer.push(
          Array.from({ length: 41 }, (_, j) =>
            frame(Math.max(0, batch * 2 - 2) + j * 0.1),
          ),
        );
    }
    const pose = buffer.advance(1 / 60, 2);
    if (
      i > 30 &&
      previous &&
      Math.abs(pose.ball[0] - previous.ball[0]) < 0.0001
    )
      stalls++;
    previous = pose;
  }
  assert.equal(stalls, 0);
});

test("same fixed replay time at 30, 60 and 120 FPS", () => {
  const results = [30, 60, 120].map((fps) => {
    const buffer = new ReplayBuffer();
    buffer.push(snapshots);
    for (let i = 0; i < fps; i++) buffer.advance(1 / fps, 2);
    return buffer.advance(0, 2);
  });
  for (const pose of results) assert(Math.abs(pose.players.p[0] - 16) < 0.001);
});

test("live one-second windows tolerate 700ms variable network delay", () => {
  const buffer = new ReplayBuffer(1.25);
  buffer.push([frame(0)]);
  let previous = null;
  let packet = 1;
  let stalls = 0;
  for (let i = 0; i < 60 * 20; i++) {
    const wall = i / 60;
    while (packet <= 20 && wall >= packet + (packet % 3 === 0 ? .7 : .05)) {
      const end = packet * 3;
      buffer.push(Array.from({ length: 61 }, (_, j) => frame(Math.max(0, end - 6) + j / 10)).filter(f => f.t <= end));
      packet++;
    }
    const pose = buffer.advance(1 / 60, 3);
    if (wall > 3 && previous && Math.abs(pose.ball[0] - previous.ball[0]) < .0001) stalls++;
    previous = pose;
  }
  assert.equal(stalls, 0);
});

test("incremental network windows do not restart animation", () => {
  const buffer = new ReplayBuffer();
  buffer.push(snapshots.slice(0, 21));
  for (let i = 0; i < 60; i++) buffer.advance(1 / 60, 2);
  const before = buffer.advance(0, 2);
  buffer.push(snapshots);
  const after = buffer.advance(1 / 60, 2);
  assert(after.players.p[0] >= before.players.p[0]);
  assert(after.players.p[0] - before.players.p[0] < 0.11);
});

test("recovery after a lost window limits motion instead of teleporting", () => {
  const buffer = new ReplayBuffer();
  buffer.push(snapshots.slice(0, 11));
  buffer.advance(1 / 60, 2);
  const before = buffer.advance(0, 2);
  buffer.push([frame(10), frame(10.1), frame(10.2)]);
  const after = buffer.advance(1 / 60, 2);
  assert(
    Math.abs(after.players.p[0] - before.players.p[0]) <=
      (9.5 * 2) / 60 + 0.001,
  );
  assert(Math.abs(after.ball[0] - before.ball[0]) <= (32 * 2) / 60 + 0.001);
});

test("waiting for a new window never accumulates an extra simulation step", () => {
  const buffer = new ReplayBuffer();
  buffer.push(snapshots.slice(0, 11));
  for (let i = 0; i < 49; i++) buffer.advance(1 / 60, 2);
  const before = buffer.advance(0, 2);
  buffer.push(snapshots);
  const after = buffer.advance(1 / 60, 2);
  assert(after.ball[0] - before.ball[0] <= (3 * 2) / 60 + 0.001);
});

test("speed changes preserve the playhead and instant mode selects the final snapshot", () => {
  const buffer = new ReplayBuffer();
  buffer.push(snapshots);
  for (let i = 0; i < 30; i++) buffer.advance(1 / 60, 1);
  const before = buffer.time;
  buffer.advance(1 / 60, 8);
  assert(buffer.time >= before && buffer.time - before < 0.2);
  assert.deepEqual(buffer.advance(0, 0, true).players.p, [22, 32]);
});

test("buffer remains bounded during a long running match", () => {
  const buffer = new ReplayBuffer();
  for (let second = 0; second < 100; second++) {
    buffer.push(Array.from({ length: 21 }, (_, i) => frame(second + i / 10)));
    for (let i = 0; i < 60; i++) buffer.advance(1 / 60, 1);
    assert(buffer.frames.length < 45);
  }
});
