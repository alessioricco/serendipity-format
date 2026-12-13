import { cpSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";

export const REPO = fileURLToPath(new URL("..", import.meta.url));
export const EXAMPLES = join(REPO, "examples");
export const TEST_FILES = ["expected-error.txt", "expected-warning.txt"];

/** A temporary directory removed after the test. */
export function tempDir(t) {
  const dir = mkdtempSync(join(tmpdir(), "serendipity-format-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return dir;
}

/** Copy an example under its own name, without the test metadata files. */
export function copyExample(t, folder) {
  const target = join(tempDir(t), basename(folder));
  cpSync(folder, target, {
    recursive: true,
    filter: (src) => !TEST_FILES.includes(basename(src)),
  });
  return target;
}

export const codes = (issues) => new Set(issues.map((i) => i.code));
