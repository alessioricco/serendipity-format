// The metadata rules and texts of SPEC sections 2-4. Mirrors python/tests/test_metadata.py.

import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import {
  chapterTime, checkMetadata, finalDescription, FormatError, metadataToJson, parseMetadata, tagsLength,
} from "../dist/index.js";
import { codes, EXAMPLES } from "./helpers.mjs";

function base(changes = {}) {
  const data = JSON.parse(readFileSync(join(EXAMPLES, "valid", "minimal-video", "metadata.json"), "utf-8"));
  return { ...data, ...changes };
}

const check = (data) => codes(checkMetadata(data));
const none = new Set();
const only = (code) => new Set([code]);

test("model", async (t) => {
  await t.test("examples round trip", () => {
    for (const name of readdirSync(join(EXAMPLES, "valid"))) {
      const text = readFileSync(join(EXAMPLES, "valid", name, "metadata.json"), "utf-8");
      assert.deepEqual(parseMetadata(text), JSON.parse(text), name);
    }
  });

  await t.test("canonical key order", () => {
    const shuffled = Object.fromEntries(Object.entries(base({
      chapters: [{ title: "a", start_seconds: 0 }, { start_seconds: 60, title: "b" }, { start_seconds: 120.5, title: "c" }],
      "x-app": { k: 1 },
    })).reverse());
    const json = metadataToJson(shuffled);
    assert.deepEqual(Object.keys(JSON.parse(json)), [
      "format_version", "kind", "producer", "created_at", "duration_seconds", "title",
      "description", "tags", "chapters", "language", "made_for_kids",
      "contains_synthetic_media", "x-app",
    ]);
    assert.match(json, /"start_seconds": 0,\n\s+"title": "a"/);
    assert.match(json, /"start_seconds": 120.5,/);
  });

  await t.test("parseMetadata rejects invalid data, NaN and a BOM", () => {
    assert.throws(() => parseMetadata(JSON.stringify(base({ title: "" }))),
      (e) => e instanceof FormatError && e.issues[0].code === "metadata_schema");
    for (const text of ['{"duration_seconds": NaN}', "﻿{}"]) {
      assert.throws(() => parseMetadata(text), (e) => e.issues[0].code === "invalid_json");
    }
    const bom = Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), Buffer.from("{}")]);
    assert.throws(() => parseMetadata(bom), (e) => e.issues[0].code === "invalid_json");
    assert.throws(() => parseMetadata(Buffer.from([0x7b, 0xff, 0x7d])), (e) => e.issues[0].code === "invalid_json");
  });
});

test("schema edges", () => {
  assert.deepEqual(check(base({ format_version: true })), only("unsupported_format_version"));
  assert.deepEqual(check(base({ duration_seconds: true })), only("metadata_schema"));
  assert.deepEqual(check(base({ created_at: "٢٠٢٦-12-13T14:00:00Z" })), only("metadata_schema"));
  assert.deepEqual(check(base({ "x-farbound": [1, 2] })), none);
  assert.deepEqual(check(base({ "X-Farbound": 1 })), only("metadata_schema"));
  assert.deepEqual(check(JSON.parse(JSON.stringify(base()).replace("{", '{"__proto__": 1, '))), only("metadata_schema"));
  assert.deepEqual(check(JSON.parse(JSON.stringify(base()).replace('"duration_seconds":600', '"duration_seconds":1e400'))), only("metadata_schema"));
  const twoChapters = [{ start_seconds: 0, title: "A" }, { start_seconds: 300, title: "B" }];
  assert.deepEqual(check(base({ chapters: twoChapters })), only("metadata_schema"));
});

test("text rules", async (t) => {
  await t.test("tag length counts quotes and commas", () => {
    assert.equal(tagsLength([]), 0);
    assert.equal(tagsLength(["ambient"]), 7);
    assert.equal(tagsLength(["ambient", "sleep music"]), 7 + 1 + 11 + 2);
    const exactly = [..."aaaa"].map(() => "a".repeat(100)).concat("b".repeat(96));
    assert.equal(tagsLength(exactly), 500);
    assert.deepEqual(check(base({ tags: exactly })), none);
    assert.deepEqual(check(base({ tags: [...exactly.slice(0, -1), "b".repeat(97)] })), only("tags_too_long"));
  });

  await t.test("chapter times", () => {
    assert.equal(chapterTime(0, false), "0:00");
    assert.equal(chapterTime(300.9, false), "5:00");
    assert.equal(chapterTime(3599, false), "59:59");
    assert.equal(chapterTime(65, true), "0:01:05");
    assert.equal(chapterTime(3725, true), "1:02:05");
  });

  await t.test("final description", () => {
    const chapters = [{ start_seconds: 0, title: "A" }, { start_seconds: 70, title: "B" }, { start_seconds: 3700, title: "C" }];
    assert.equal(finalDescription(base({ duration_seconds: 4000, description: "Hello.", chapters })),
      "Hello.\n\n0:00:00 A\n0:01:10 B\n1:01:40 C");
    assert.equal(finalDescription(base({ description: "Hello." })), "Hello.");
  });

  await t.test("chapter rules", () => {
    const withStarts = (starts, duration = 600) =>
      check(base({ duration_seconds: duration, chapters: starts.map((s) => ({ start_seconds: s, title: "x" })) }));
    assert.deepEqual(withStarts([0, 10, 20], 30), none);
    assert.deepEqual(withStarts([0, 10, 20], 29.9), only("invalid_chapters"));
    assert.deepEqual(withStarts([0, 20, 20]), only("invalid_chapters"));
    assert.deepEqual(withStarts([0, 30, 20]), only("invalid_chapters"));
    assert.deepEqual(withStarts([0, 30, 600]), only("invalid_chapters"));
  });

  await t.test("description limit counts chapter lines", () => {
    const chapters = [0, 100, 200].map((s) => ({ start_seconds: s, title: "x" }));
    const lines = "\n\n0:00 x\n1:40 x\n3:20 x".length;
    assert.deepEqual(check(base({ description: "a".repeat(5000 - lines), chapters })), none);
    assert.deepEqual(check(base({ description: "a".repeat(5001 - lines), chapters })), only("description_too_long"));
  });

  await t.test("lengths count code points, not UTF-16 units", () => {
    assert.deepEqual(check(base({ title: "🎵".repeat(100) })), none);
    assert.deepEqual(check(base({ title: "🎵".repeat(101) })), only("metadata_schema"));
    assert.equal(tagsLength(["🎵".repeat(100)]), 100);
  });
});
