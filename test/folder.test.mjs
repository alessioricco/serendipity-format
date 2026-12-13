// Writing and sealing folders, and the rules the examples do not cover.
// Mirrors python/tests/test_folder.py.

import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { errors, FormatError, metadataToJson, seal, validate, verify, writeMetadata } from "../dist/index.js";
import { main } from "../dist/cli.js";
import { codes, REPO, tempDir } from "./helpers.mjs";

function metadata(changes = {}) {
  return {
    format_version: 1, kind: "video", producer: { name: "test", version: "1" },
    created_at: "2026-12-13T14:00:00Z", duration_seconds: 60, title: "A title",
    description: "A description.", tags: ["ambient"], language: "en",
    made_for_kids: false, contains_synthetic_media: false, ...changes,
  };
}

function setup(t) {
  const tmp = tempDir(t);
  const folder = join(tmp, "my-video");
  writeMetadata(folder, metadata());
  writeFileSync(join(folder, "video.mp4"), "video");
  writeFileSync(join(folder, "thumbnail.jpg"), "jpg");
  return { tmp, folder, check: (options) => codes(validate(folder, options)) };
}

test("write and seal", async (t) => {
  await t.test("write then seal is valid", (t) => {
    const { folder, check } = setup(t);
    assert.deepEqual(check(), new Set(["not_ready"]));
    const ready = seal(folder);
    assert.deepEqual(validate(folder), []);
    assert.deepEqual(ready.files.map((f) => f.path), ["metadata.json", "thumbnail.jpg", "video.mp4", "youtube.txt"]);
  });

  await t.test("writeMetadata is canonical and drops undefined fields", (t) => {
    const { folder } = setup(t);
    const shuffled = Object.fromEntries(Object.entries(metadata({ category: undefined })).reverse());
    writeMetadata(folder, shuffled);
    assert.equal(readFileSync(join(folder, "metadata.json"), "utf-8"), metadataToJson(metadata()));
  });

  await t.test("writeMetadata unseals", (t) => {
    const { folder } = setup(t);
    seal(folder);
    writeMetadata(folder, metadata({ title: "New title" }));
    assert.equal(existsSync(join(folder, "ready.json")), false);
  });

  await t.test("writeMetadata rejects invalid metadata and writes nothing", (t) => {
    const { folder } = setup(t);
    const before = readFileSync(join(folder, "metadata.json"));
    assert.throws(() => writeMetadata(folder, metadata({ title: "<b>" })), FormatError);
    assert.deepEqual(readFileSync(join(folder, "metadata.json")), before);
  });

  await t.test("seal refuses an invalid folder", (t) => {
    const { folder } = setup(t);
    writeFileSync(join(folder, "notes.txt"), "hi");
    assert.throws(() => seal(folder), (e) => e instanceof FormatError
      && e.issues.map((i) => i.code).join() === "unexpected_file");
    assert.equal(existsSync(join(folder, "ready.json")), false);
  });

  await t.test("seal skips source/ and hidden files", (t) => {
    const { folder } = setup(t);
    mkdirSync(join(folder, "source"));
    writeFileSync(join(folder, "source", "setup.json"), "{}");
    writeFileSync(join(folder, ".DS_Store"), "x");
    mkdirSync(join(folder, "captions"));
    writeFileSync(join(folder, "captions", "en.vtt"), "WEBVTT\n");
    writeFileSync(join(folder, "captions", ".hidden"), "x");
    const paths = seal(folder).files.map((f) => f.path);
    assert.ok(paths.includes("captions/en.vtt"));
    assert.ok(!paths.some((p) => p.startsWith("source") || p.startsWith(".") || p.includes("/.")));
    writeFileSync(join(folder, "source", "log.txt"), "changed after sealing");
    assert.deepEqual(validate(folder), []);
  });

  await t.test("sealed_at is UTC without fractions", (t) => {
    const { folder } = setup(t);
    const ready = seal(folder, { sealedAt: new Date("2026-12-13T16:30:05.999+01:00") });
    assert.equal(ready.sealed_at, "2026-12-13T15:30:05Z");
  });

  await t.test("a short without a thumbnail", (t) => {
    const { folder } = setup(t);
    writeMetadata(folder, metadata({ kind: "short" }));
    unlinkSync(join(folder, "thumbnail.jpg"));
    seal(folder);
    assert.deepEqual(validate(folder), []);
  });
});

test("rules", async (t) => {
  await t.test("captions", (t) => {
    const { folder, check } = setup(t);
    const captions = join(folder, "captions");
    mkdirSync(captions);
    writeFileSync(join(captions, "pt-BR.srt"), "1\n");
    writeFileSync(join(captions, "en.vtt"), "WEBVTT\n");
    seal(folder);
    assert.deepEqual(validate(folder), []);
    for (const bad of ["en.srt", "english.vtt", "en.txt", "sub"]) {
      const path = join(captions, bad);
      if (bad === "sub") mkdirSync(path); else writeFileSync(path, "x");
      assert.ok(check().has("unexpected_file"), bad);
      rmSync(path, { recursive: true });
    }
  });

  await t.test("folder name", (t) => {
    const { tmp, folder } = setup(t);
    for (const [name, ok] of [["a", true], ["A.b_c-1", true], ["_x", false], ["a b", false], ["a".repeat(101), false]]) {
      const target = join(tmp, name);
      cpSync(folder, target, { recursive: true });
      assert.equal(codes(validate(target)).has("invalid_folder_name"), !ok, name);
      rmSync(target, { recursive: true });
    }
  });

  await t.test("a required name used by a directory", (t) => {
    const { folder, check } = setup(t);
    unlinkSync(join(folder, "video.mp4"));
    mkdirSync(join(folder, "video.mp4"));
    const found = check();
    assert.ok(found.has("unexpected_file") && found.has("missing_file"));
  });

  await t.test("a missing file is reported once", (t) => {
    const { folder } = setup(t);
    seal(folder);
    unlinkSync(join(folder, "video.mp4"));
    assert.deepEqual(validate(folder).map((i) => [i.code, i.path]), [["missing_file", "video.mp4"]]);
  });

  await t.test("ready.json problems", (t) => {
    const { folder, check } = setup(t);
    const ready = seal(folder);
    const cases = {
      unsupported_format_version: { ...ready, format_version: 2 },
      ready_schema: { ...ready, files: [...ready.files, ready.files[0]] },
    };
    for (const [code, content] of Object.entries(cases)) {
      writeFileSync(join(folder, "ready.json"), JSON.stringify(content));
      assert.deepEqual(check(), new Set([code]));
    }
    writeFileSync(join(folder, "ready.json"), "{");
    assert.deepEqual(check(), new Set(["invalid_json"]));
  });

  await t.test("verify checks only the seal", (t) => {
    const { folder, check } = setup(t);
    seal(folder);
    writeFileSync(join(folder, "notes.txt"), "hi");
    assert.deepEqual(codes(verify(folder)), new Set(["unlisted_file"]));
    assert.deepEqual(check(), new Set(["unexpected_file", "unlisted_file"]));
  });

  await t.test("not a folder", (t) => {
    assert.throws(() => validate(join(tempDir(t), "nope")), /not a folder/);
  });
});

test("command line", async (t) => {
  const run = (args) => {
    const out = [];
    const status = main(args, (line) => out.push(line), (line) => out.push(line));
    return { status, out: out.join("\n") };
  };

  await t.test("seal and validate", (t) => {
    const { folder } = setup(t);
    assert.equal(run(["validate", folder]).status, 1);
    assert.equal(run(["seal", folder]).status, 0);
    const result = run(["validate", "--no-checksums", folder]);
    assert.equal(result.status, 0, result.out);
    assert.ok(result.out.endsWith("valid"));
  });

  await t.test("seal reports errors", (t) => {
    const { folder } = setup(t);
    writeFileSync(join(folder, "notes.txt"), "hi");
    const result = run(["seal", folder]);
    assert.equal(result.status, 1);
    assert.match(result.out, /unexpected_file/);
  });

  await t.test("usage errors", (t) => {
    assert.equal(run([]).status, 2);
    assert.equal(run(["validate"]).status, 2);
    assert.equal(run(["validate", "--bogus", "x"]).status, 2);
    assert.equal(run(["validate", join(tempDir(t), "nope")]).status, 2);
  });

  await t.test("the installed bin runs", () => {
    const result = spawnSync(process.execPath, [join(REPO, "dist", "cli.js"), "--version"], { encoding: "utf-8" });
    assert.equal(result.status, 0, result.stderr);
    assert.equal(result.stdout.trim(), JSON.parse(readFileSync(join(REPO, "package.json"), "utf-8")).version);
  });
});
