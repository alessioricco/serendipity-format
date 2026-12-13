/** JSON reading and writing that behaves the same as the Python library. */

import { renameSync, writeFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";

// fatal: invalid UTF-8 is an error. ignoreBOM: keep a BOM, so JSON.parse rejects it.
const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });

/** Parse strict UTF-8 JSON. Throws on invalid UTF-8, a BOM or bad JSON. */
export function loads(data: Uint8Array | string): unknown {
  const text = typeof data === "string" ? data : decoder.decode(data);
  return JSON.parse(text);
}

/** JSON.stringify(value, null, 2) plus a final newline, as Python's dumps writes it. */
export function dumps(value: unknown): string {
  return JSON.stringify(value, null, 2) + "\n";
}

/**
 * Write UTF-8 text, replacing `path` in one step. The temporary file is hidden, so
 * consumers ignore it if the write is interrupted.
 */
export function writeAtomic(path: string, text: string): void {
  const tmp = join(dirname(path), `.${basename(path)}.tmp`);
  writeFileSync(tmp, text, "utf-8");
  renameSync(tmp, path);
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Length in Unicode code points, as JSON Schema and Python count it. */
export function codePoints(text: string): number {
  let n = 0;
  for (const _ of text) n++;
  return n;
}

/** Python's repr() of a JSON value, for messages that match the Python library. */
export function repr(value: unknown): string {
  if (typeof value === "string") return `'${value}'`;
  if (value === true) return "True";
  if (value === false) return "False";
  if (value === null) return "None";
  return JSON.stringify(value);
}
