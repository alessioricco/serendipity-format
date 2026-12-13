/** Content folders: validate, verify, seal and write (SPEC sections 1, 4 and 5). */

import { createHash } from "node:crypto";
import {
  closeSync, mkdirSync, openSync, readdirSync, readFileSync, readSync, realpathSync, rmSync,
  statSync, type Stats,
} from "node:fs";
import { basename, join } from "node:path";

import { errors, FormatError, type Issue, issue } from "./issues.js";
import { dumps, isObject, loads, repr, writeAtomic } from "./json.js";
import {
  canonical, checkMetadata, FORMAT_VERSION, METADATA_FILE, type Metadata, timestamp, youtubeTxt,
} from "./metadata.js";
import { jsonEqual, load } from "./schema.js";

export const READY_FILE = "ready.json";
export const YOUTUBE_TXT_FILE = "youtube.txt";
export const VIDEO_FILE = "video.mp4";
const CAPTIONS = "captions";
const SOURCE = "source";
const REQUIRED_FILES = [VIDEO_FILE, METADATA_FILE, YOUTUBE_TXT_FILE];
const THUMBNAILS = ["thumbnail.jpg", "thumbnail.jpeg", "thumbnail.png"];
const ALLOWED_FILES = new Set([...REQUIRED_FILES, ...THUMBNAILS, READY_FILE]);
const ALLOWED_DIRS = new Set([CAPTIONS, SOURCE]);

const FOLDER_NAME = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
const CAPTION_NAME = /^([A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)\.(vtt|srt)$/;
const HASH_CHUNK = 1024 * 1024;

/** One file listed in ready.json. */
export interface ReadyFile {
  path: string;
  size: number;
  sha256: string;
}

/** The content of ready.json (SPEC section 5). */
export interface Ready {
  format_version: 1;
  sealed_at: string;
  files: ReadyFile[];
}

export interface CheckOptions {
  /** Check SHA-256 as well as sizes. Default true. */
  checksums?: boolean;
}

/** stat that follows symlinks, like Python's Path.is_file(); undefined if absent. */
function stat(path: string): Stats | undefined {
  try {
    return statSync(path);
  } catch {
    return undefined;
  }
}

const isFile = (path: string) => stat(path)?.isFile() ?? false;
const isDir = (path: string) => stat(path)?.isDirectory() ?? false;

/** Non-hidden entry names, sorted for a stable issue order. */
function entries(directory: string): string[] {
  return readdirSync(directory).filter((name) => !name.startsWith(".")).sort();
}

function folderPath(folder: string): string {
  let path: string;
  try {
    path = realpathSync(folder);
  } catch {
    throw new Error(`not a folder: ${folder}`);
  }
  if (!isDir(path)) throw new Error(`not a folder: ${folder}`);
  return path;
}

function readJson(path: string, rel: string): { data?: unknown; problem?: Issue } {
  try {
    return { data: loads(readFileSync(path)) };
  } catch (error) {
    return { problem: issue("invalid_json", `not valid JSON: ${(error as Error).message}`, rel) };
  }
}

function sha256(path: string): string {
  const hash = createHash("sha256");
  const buffer = Buffer.allocUnsafe(HASH_CHUNK);
  const fd = openSync(path, "r");
  try {
    let read: number;
    while ((read = readSync(fd, buffer, 0, HASH_CHUNK, null)) > 0) hash.update(buffer.subarray(0, read));
  } finally {
    closeSync(fd);
  }
  return hash.digest("hex");
}

/** The files that ready.json lists: all but ready.json, hidden files and source/. */
export function sealableFiles(folder: string): Map<string, string> {
  const found = new Map<string, string>();
  const walk = (directory: string, prefix: string): void => {
    for (const name of entries(directory)) {
      const rel = prefix + name;
      if (rel === READY_FILE || rel === SOURCE) continue;
      const full = join(directory, name);
      if (isDir(full)) walk(full, `${rel}/`);
      else if (isFile(full)) found.set(rel, full);
    }
  };
  walk(folderPath(folder), "");
  return found;
}

function layoutIssues(root: string): Issue[] {
  const issues: Issue[] = [];
  for (const name of entries(root)) {
    const full = join(root, name);
    if (ALLOWED_FILES.has(name) && isFile(full)) continue;
    if (ALLOWED_DIRS.has(name) && isDir(full)) continue;
    issues.push(issue("unexpected_file", "not allowed at the top of the folder", name));
  }
  for (const name of REQUIRED_FILES) {
    if (!isFile(join(root, name))) issues.push(issue("missing_file", "required file is missing", name));
  }

  const captions = join(root, CAPTIONS);
  if (isDir(captions)) {
    const languages = new Map<string, string>();
    for (const name of entries(captions)) {
      const rel = `${CAPTIONS}/${name}`;
      const match = CAPTION_NAME.exec(name);
      if (!match || !isFile(join(captions, name))) {
        issues.push(issue("unexpected_file", "captions must be <language>.vtt or <language>.srt", rel));
        continue;
      }
      const language = match[1]!.toLowerCase();
      const first = languages.get(language);
      if (first !== undefined) {
        issues.push(issue("unexpected_file", `second caption file for language ${match[1]} (first: ${first})`, rel));
      } else {
        languages.set(language, rel);
      }
    }
  }
  return issues;
}

function contentIssues(root: string): Issue[] {
  const issues: Issue[] = [];
  const name = basename(root);
  if (!FOLDER_NAME.test(name)) {
    issues.push(issue("invalid_folder_name",
      `folder name ${repr(name)} must match ^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`));
  }
  issues.push(...layoutIssues(root));

  let data: unknown;
  let metadataOk = false;
  if (isFile(join(root, METADATA_FILE))) {
    const read = readJson(join(root, METADATA_FILE), METADATA_FILE);
    if (read.problem) {
      issues.push(read.problem);
    } else {
      data = read.data;
      const found = checkMetadata(data);
      issues.push(...found);
      metadataOk = found.length === 0;
    }
  }

  const thumbnails = THUMBNAILS.filter((t) => isFile(join(root, t)));
  const kind = isObject(data) ? data.kind : undefined;
  if (thumbnails.length > 1) {
    issues.push(issue("thumbnail_count", `more than one thumbnail: ${thumbnails.join(", ")}`));
  } else if (thumbnails.length === 0 && kind === "video") {
    issues.push(issue("thumbnail_count", "a folder with kind video needs a thumbnail"));
  }

  const youtube = join(root, YOUTUBE_TXT_FILE);
  if (metadataOk && isFile(youtube)) {
    const expected = Buffer.from(youtubeTxt(data as Metadata), "utf-8");
    if (!readFileSync(youtube).equals(expected)) {
      issues.push(issue("youtube_txt_mismatch", "differs from metadata.json; metadata.json wins",
        YOUTUBE_TXT_FILE, "warning"));
    }
  }
  return issues;
}

function readyIssues(root: string, checksums: boolean): Issue[] {
  const path = join(root, READY_FILE);
  if (!isFile(path)) return [issue("not_ready", "no ready.json: the folder is not complete", READY_FILE)];
  const read = readJson(path, READY_FILE);
  if (read.problem) return [read.problem];
  const data = read.data;
  if (isObject(data) && Object.hasOwn(data, "format_version")) {
    if (!jsonEqual(data.format_version, FORMAT_VERSION)) {
      return [issue("unsupported_format_version", `format_version ${repr(data.format_version)} is not supported`, READY_FILE)];
    }
  }
  const messages = load("ready").errors(data);
  if (!messages.length) {
    const paths = (data as Ready).files.map((f) => f.path);
    const duplicates = [...new Set(paths.filter((p, i) => paths.indexOf(p) !== i))].sort();
    messages.push(...duplicates.map((p) => `/files: ${repr(p)} is listed more than once`));
  }
  if (messages.length) return messages.map((m) => issue("ready_schema", m, READY_FILE));

  const issues: Issue[] = [];
  const present = sealableFiles(root);
  const listed = new Map((data as Ready).files.map((f) => [f.path, f]));
  for (const [rel, entry] of listed) {
    const full = present.get(rel);
    if (full === undefined) {
      issues.push(issue("missing_file", "listed in ready.json but missing", rel));
      continue;
    }
    const size = statSync(full).size;
    if (size !== entry.size) {
      issues.push(issue("checksum_mismatch", `size ${size} differs from ${entry.size} in ready.json`, rel));
    } else if (checksums && sha256(full) !== entry.sha256) {
      issues.push(issue("checksum_mismatch", "SHA-256 differs from ready.json", rel));
    }
  }
  for (const rel of present.keys()) {
    if (!listed.has(rel)) issues.push(issue("unlisted_file", "present but not listed in ready.json", rel));
  }
  return issues;
}

function unique(issues: Issue[]): Issue[] {
  const seen = new Set<string>();
  return issues.filter((i) => {
    const key = `${i.code}\u0000${i.path ?? ""}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

/**
 * Every issue in a content folder. The folder may be uploaded if none is an error.
 * With `checksums: false`, ready.json is checked by size only.
 */
export function validate(folder: string, { checksums = true }: CheckOptions = {}): Issue[] {
  const root = folderPath(folder);
  return unique([...contentIssues(root), ...readyIssues(root, checksums)]);
}

/** Only the ready.json checks: the folder is sealed and unchanged since sealing. */
export function verify(folder: string, { checksums = true }: CheckOptions = {}): Issue[] {
  return readyIssues(folderPath(folder), checksums);
}

/**
 * Write ready.json, making the folder complete (SPEC 5). Returns its content.
 *
 * Run it last, on the machine that will upload. Throws FormatError, and writes nothing,
 * if the folder has errors other than not being sealed. An existing ready.json is
 * replaced.
 */
export function seal(folder: string, { sealedAt }: { sealedAt?: Date } = {}): Ready {
  const root = folderPath(folder);
  const problems = errors(contentIssues(root));
  if (problems.length) throw new FormatError(problems);
  const files = [...sealableFiles(root)]
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([rel, full]) => ({ path: rel, size: statSync(full).size, sha256: sha256(full) }));
  const ready: Ready = { format_version: FORMAT_VERSION, sealed_at: timestamp(sealedAt ?? new Date()), files };
  writeAtomic(join(root, READY_FILE), dumps(ready));
  return ready;
}

/**
 * Write metadata.json and youtube.txt, creating the folder if needed.
 *
 * metadata.json is always written in the canonical form (key order of SPEC section 2),
 * so both libraries write the same bytes. Throws FormatError, and writes nothing, if
 * the metadata is not valid. Removes ready.json first: a changed folder is not complete
 * until it is sealed again.
 */
export function writeMetadata(folder: string, metadata: Metadata): void {
  // Check what will be written: a JSON round trip drops `undefined` optional fields.
  const data = JSON.parse(JSON.stringify(metadata)) as Metadata;
  const problems = checkMetadata(data);
  if (problems.length) throw new FormatError(problems);
  mkdirSync(folder, { recursive: true });
  rmSync(join(folder, READY_FILE), { force: true });
  writeAtomic(join(folder, METADATA_FILE), dumps(canonical(data)));
  writeAtomic(join(folder, YOUTUBE_TXT_FILE), youtubeTxt(data));
}
