// channel.md: the shared cases in examples/channel-cases.json, and what JSON cannot say.
// Mirrors python/tests/test_channel.py.

import assert from "node:assert/strict";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";

import { FormatError, readChannelFile, resolveChannel, validate, writeChannelFile } from "../dist/index.js";
import { codes, copyExample, EXAMPLES, tempDir } from "./helpers.mjs";

const CASES = JSON.parse(readFileSync(join(EXAMPLES, "channel-cases.json"), "utf-8"));
const LIST = "PLexample-aaaaaaa";

function issuesOf(call) {
  try {
    call();
  } catch (error) {
    assert.ok(error instanceof FormatError, String(error));
    return error.issues;
  }
  assert.fail("no FormatError");
}

const fails = (call, code) => assert.deepEqual(issuesOf(call).map((i) => i.code), [code]);

test("shared cases", async (t) => {
  for (const { name, files, folder, expected, problems } of CASES) {
    await t.test(name, (t) => {
      const root = tempDir(t);
      const target = join(root, folder);
      mkdirSync(target, { recursive: true });
      for (const [path, text] of Object.entries(files)) {
        mkdirSync(dirname(join(root, path)), { recursive: true });
        writeFileSync(join(root, path), text);
      }
      if (expected) {
        assert.deepEqual(resolveChannel(target, root), expected);
        return;
      }
      const issues = issuesOf(() => resolveChannel(target, root));
      assert.deepEqual(issues.map((i) => [i.path, i.message]), problems);
      assert.deepEqual(codes(issues), new Set(["invalid_channel_file"]));
    });
  }
});

test("the folder must be inside the root", (t) => {
  const tmp = tempDir(t);
  mkdirSync(join(tmp, "a"));
  mkdirSync(join(tmp, "ab"));
  for (const folder of [tmp, join(tmp, "ab")]) {
    assert.throws(() => resolveChannel(folder, join(tmp, "a")), /not inside/);
  }
  assert.throws(() => resolveChannel(join(tmp, "none"), tmp), /not a folder/);
});

test("files above the root are ignored", (t) => {
  const tmp = tempDir(t);
  writeFileSync(join(tmp, "channel.md"), "nonsense");
  mkdirSync(join(tmp, "a"));
  assert.equal(resolveChannel(join(tmp, "a"), join(tmp, "a")).channel, null);
});

test("write and read", (t) => {
  const tmp = tempDir(t);
  const folder = join(tmp, "new", "tree");
  writeChannelFile(folder, { channel: "@ChannelA", playlist: `https://www.youtube.com/playlist?list=${LIST}` });
  assert.equal(readFileSync(join(folder, "channel.md"), "utf-8"), `channel: @ChannelA\nplaylist: ${LIST}\n`);
  assert.deepEqual(readChannelFile(folder), { channel: "@ChannelA", playlist_id: LIST });
  writeChannelFile(folder, { playlist: LIST });
  assert.deepEqual(readChannelFile(folder), { channel: null, playlist_id: LIST });
  assert.equal(readChannelFile(tmp), null);
});

test("write refuses bad values and writes nothing", (t) => {
  const folder = join(tempDir(t), "none");
  for (const values of [{}, { channel: "" }, { channel: "ChannelA" }, { playlist: "x" }, { channel: " @ChannelA" },
    { channel: `@ChannelA\nplaylist: ${LIST}` }, { channel: "@Channel\ud800" }]) {
    fails(() => writeChannelFile(folder, values), "invalid_channel_file");
  }
  assert.equal(existsSync(folder), false);
});

test("unreadable files are errors", (t) => {
  const tmp = tempDir(t);
  const file = join(tmp, "channel.md");
  writeFileSync(file, Buffer.from([...Buffer.from("channel: @Channel"), 0xff, 0x0a]));
  fails(() => readChannelFile(tmp), "invalid_channel_file");
  rmSync(file);
  mkdirSync(file);
  fails(() => readChannelFile(tmp), "invalid_channel_file");
});

test("not in a video folder", (t) => {
  const folder = copyExample(t, join(EXAMPLES, "valid", "minimal-video"));
  fails(() => writeChannelFile(folder, { channel: "@ChannelA" }), "unexpected_file");
  writeFileSync(join(folder, "channel.md"), "channel: @ChannelA\n");
  assert.ok(codes(validate(folder)).has("unexpected_file"));
});
