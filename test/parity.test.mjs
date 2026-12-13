// The Python and Node libraries give the same issue codes and write the same bytes for the
// same metadata, including edge cases the examples do not cover. Needs python3 (3.11+);
// skipped without it, unless REQUIRE_PARITY is set (CI sets it), then it fails.

import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { checkMetadata, finalDescription, metadataToJson, youtubeTxt } from "../dist/index.js";
import { EXAMPLES, REPO } from "./helpers.mjs";

const PYTHON = process.env.PYTHON ?? "python3";
const base = JSON.parse(readFileSync(join(EXAMPLES, "valid", "full-video", "metadata.json"), "utf-8"));
const chapters = (...starts) => starts.map((s, i) => ({ start_seconds: s, title: `Part ${i + 1}` }));
const variant = (changes) => ({ ...base, ...changes });
const without = (key) => Object.fromEntries(Object.entries(base).filter(([k]) => k !== key));

const METADATA = [
  base,
  without("chapters"),
  without("social"),
  variant({ kind: "short", producer: { name: "p" } }),
  // Text: Unicode, emoji, escapes, control characters, lone surrogates.
  variant({ title: "Città di notte, 夜の街 🎵" }),
  variant({ title: "🎵".repeat(100) }),
  variant({ title: "🎵".repeat(101) }),
  variant({ description: "Line 1\r\nLine 2\ttab \u0001 \u007f   \"quoted\" \\ back" }),
  variant({ description: "lone \ud800 surrogate" }),
  variant({ title: "a < b" }),
  variant({ description: "" }),
  // Tags: spaces, total length boundary, forbidden characters.
  variant({ tags: ["a b", "c d e", "🎵🎵"] }),
  variant({ tags: [...Array(4)].map(() => "a".repeat(100)).concat("b".repeat(96)) }),
  variant({ tags: [...Array(4)].map(() => "a".repeat(100)).concat("b".repeat(97)) }),
  variant({ tags: [...Array(5)].map(() => "a b".repeat(33)) }),
  variant({ tags: ["a,b"] }),
  variant({ tags: [""] }),
  // Hashtags: whitespace classes differ between Python and ECMA-262 regex engines.
  variant({ social: { hashtags: ["ok", "nbsp tag"] } }),
  variant({ social: { hashtags: ["fs\u001ctag"] } }),
  variant({ social: { hashtags: ["bom﻿tag"] } }),
  variant({ social: { hashtags: ["#tag"] } }),
  // Chapters and duration, short and long videos.
  variant({ duration_seconds: 3599.9, chapters: chapters(0, 60.75, 3589.9) }),
  variant({ duration_seconds: 3600, chapters: chapters(0, 1800, 3590) }),
  variant({ duration_seconds: 36000.5, chapters: chapters(0, 3725.4, 35999) }),
  variant({ duration_seconds: 30, chapters: chapters(0, 10, 20) }),
  variant({ duration_seconds: 29.999, chapters: chapters(0, 10, 20) }),
  variant({ chapters: chapters(0, 20, 20) }),
  variant({ chapters: chapters(0.5, 20, 40) }),
  variant({ chapters: chapters(0, 30, 600) }),
  variant({ chapters: chapters(0, 300) }),
  variant({ description: "", chapters: chapters(0, 100, 200) }),
  variant({ description: "a".repeat(4970), chapters: chapters(0, 100, 200) }),
  variant({ description: "a".repeat(4985), chapters: chapters(0, 100, 200) }),
  // Numbers.
  variant({ duration_seconds: 1e-7, chapters: undefined }),
  variant({ duration_seconds: 1.5e16 }),
  variant({ duration_seconds: 0 }),
  variant({ duration_seconds: -1 }),
  variant({ duration_seconds: "600" }),
  variant({ "x-numbers": [0.1 + 0.2, 1e21, 1e-7, -0, 2 ** 53, 123456789.125, 5e-324] }),
  // Keys and versions.
  variant({ format_version: 2 }),
  variant({ format_version: "1" }),
  variant({ format_version: true }),
  without("format_version"),
  without("language"),
  variant({ visibility: "private" }),
  variant({ "x-": 1 }),
  variant({ "x-Upper": 1 }),
  variant({ "x-app": { nested: [1, { deep: null }] } }),
  variant({ producer: { name: "p", extra: 1 } }),
  variant({ language: "pt-BR" }),
  variant({ language: "english" }),
  variant({ created_at: "2026-12-13T14:00:00+01:00" }),
  variant({ created_at: "2026-12-13 14:00:00Z" }),
  variant({ created_at: "2026-12-13T14:00:00.123456Z" }),
  variant({ playlist_id: "PL_abc-DEF123" }),
  variant({ playlist_id: "short" }),
  variant({ category: "" }),
  [],
  "metadata",
  null,
].map((m) => (m && typeof m === "object" ? JSON.parse(JSON.stringify(m)) : m));

const NUMBERS = [0, -0, 600, 600.5, 0.1, 0.1 + 0.2, 1e-6, 1e-7, 1.5e-7, 1.5e16, 1e20, 1e21,
  1.25e300, -2.5, 2 ** 53, 2 ** 53 + 2, 123e-20, 5e-324, 1.7976931348623157e308];

function runPython() {
  const input = JSON.stringify({ metadata: METADATA, numbers: NUMBERS });
  return spawnSync(PYTHON, [join(REPO, "test", "parity.py")], {
    input,
    encoding: "utf-8",
    env: { ...process.env, PYTHONPATH: join(REPO, "python", "src") },
  });
}

const python = runPython();
const skip = python.error && !process.env.REQUIRE_PARITY ? `${PYTHON} not available` : false;

test("Python and Node agree", { skip }, async (t) => {
  assert.equal(python.error, undefined, `cannot run ${PYTHON}: ${python.error?.message}`);
  assert.equal(python.status, 0, python.stderr);
  const results = JSON.parse(python.stdout);

  await t.test("number formatting", () => {
    assert.equal(results.numbers, JSON.stringify(NUMBERS, null, 2) + "\n");
  });

  for (const [index, data] of METADATA.entries()) {
    await t.test(`metadata case ${index}`, () => {
      const issues = checkMetadata(data);
      const valid = issues.length === 0;
      const expected = results.metadata[index];
      assert.deepEqual(issues.map((i) => [i.code, i.path]), expected.issues, JSON.stringify(data).slice(0, 200));
      assert.equal(valid ? metadataToJson(data) : null, expected.json);
      assert.equal(valid ? finalDescription(data) : null, expected.final_description);
      assert.equal(valid ? youtubeTxt(data) : null, expected.youtube_txt);
    });
  }
});
