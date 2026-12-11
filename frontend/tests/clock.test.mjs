import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import ts from "typescript";
const directory = await mkdtemp(join(tmpdir(), "draft-clock-"));
const compiled = ts
  .transpileModule(
    await readFile(
      new URL("../src/simulation/clock.ts", import.meta.url),
      "utf8",
    ),
    {
      compilerOptions: {
        target: ts.ScriptTarget.ES2022,
        module: ts.ModuleKind.ESNext,
      },
    },
  )
  .outputText.replace(
    /from ["']react["']/,
    `from ${JSON.stringify(import.meta.resolve("react"))}`,
  );
await writeFile(join(directory, "clock.mjs"), compiled);
const { publishClock, formatClock } = await import(
  pathToFileURL(join(directory, "clock.mjs")).href
);
await rm(directory, { recursive: true });
test("missed display frames show intermediate seconds without slowing the field", () => {
  const seen = [0, 0.5, 1.1, 3.2, 3.9, 4.3, 5.2].map((v) =>
    publishClock("display", v),
  );
  assert.deepEqual(seen, [0, 0, 1, 2, 3, 4, 5]);
  assert.equal(publishClock("display", 4), 5);
});
test("instant result and opening a different replay allow an explicit seek", () => {
  assert.equal(publishClock("seek", 12), 12);
  assert.equal(publishClock("seek", 5400, true), 5400);
  assert.equal(publishClock("seek", 0, true), 0);
  assert.equal(formatClock(5400), "90:00");
  assert.equal(formatClock(60 - 1e-8), "01:00");
});
