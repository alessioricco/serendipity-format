// Every folder in examples/ gives exactly the expected error or warning codes.

import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { errors, seal, validate, warnings, youtubeTxt } from "../dist/index.js";
import { codes, copyExample, EXAMPLES, TEST_FILES } from "./helpers.mjs";

const SEALED_AT = new Date("2026-12-13T15:00:00Z");

function folders(group) {
  return readdirSync(join(EXAMPLES, group)).sort().map((name) => join(EXAMPLES, group, name));
}

function expected(folder, name) {
  const path = join(folder, name);
  return existsSync(path) ? new Set([readFileSync(path, "utf-8").trim()]) : new Set();
}

test("every example reports exactly its expected codes", async (t) => {
  for (const group of ["valid", "invalid"]) {
    for (const folder of folders(group)) {
      await t.test(`${group}/${folder.split("/").pop()}`, (t) => {
        const issues = validate(copyExample(t, folder));
        assert.deepEqual(codes(errors(issues)), expected(folder, TEST_FILES[0]), JSON.stringify(issues));
        assert.deepEqual(codes(warnings(issues)), expected(folder, TEST_FILES[1]), JSON.stringify(issues));
      });
    }
  }
});

test("a size-only check misses a same-size change", (t) => {
  const folder = copyExample(t, join(EXAMPLES, "valid", "minimal-video"));
  const video = join(folder, "video.mp4");
  writeFileSync(video, Buffer.alloc(statSync(video).size));
  assert.deepEqual(errors(validate(folder, { checksums: false })), []);
  assert.deepEqual(codes(validate(folder)), new Set(["checksum_mismatch"]));
});

test("seal reproduces the examples' ready.json", async (t) => {
  for (const folder of folders("valid")) {
    await t.test(folder.split("/").pop(), (t) => {
      const copy = copyExample(t, folder);
      rmSync(join(copy, "ready.json"));
      seal(copy, { sealedAt: SEALED_AT });
      assert.equal(readFileSync(join(copy, "ready.json"), "utf-8"), readFileSync(join(folder, "ready.json"), "utf-8"));
    });
  }
});

test("youtubeTxt reproduces the examples' youtube.txt", () => {
  for (const folder of folders("valid")) {
    if (existsSync(join(folder, TEST_FILES[1]))) continue; // the stale-youtube-txt example
    const data = JSON.parse(readFileSync(join(folder, "metadata.json"), "utf-8"));
    assert.equal(youtubeTxt(data), readFileSync(join(folder, "youtube.txt"), "utf-8"), folder);
  }
});
