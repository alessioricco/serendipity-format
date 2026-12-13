/** metadata.json: its type, its rules (SPEC sections 2-4) and the generated texts. */

import { FormatError, type Issue, issue } from "./issues.js";
import { codePoints, dumps, isObject, loads, repr } from "./json.js";
import { jsonEqual, load } from "./schema.js";

export const FORMAT_VERSION = 1;
export const MAX_TAGS_LENGTH = 500;
export const MAX_DESCRIPTION_LENGTH = 5000;
export const MIN_CHAPTER_SECONDS = 10;
export const LONG_VIDEO_SECONDS = 3600;
export const METADATA_FILE = "metadata.json";

export interface Producer {
  name: string;
  version?: string;
}

export interface Chapter {
  start_seconds: number;
  title: string;
}

export interface Social {
  caption?: string;
  hashtags?: string[];
}

/**
 * The content of metadata.json (SPEC section 2), with the file's own key names.
 * Keys starting with `x-` hold producer-specific data, which consumers ignore.
 */
export interface Metadata {
  format_version: 1;
  kind: "video" | "short";
  producer: Producer;
  created_at: string;
  duration_seconds: number;
  title: string;
  description: string;
  tags: string[];
  chapters?: Chapter[];
  language: string;
  category?: string;
  playlist_id?: string;
  made_for_kids: boolean;
  contains_synthetic_media: boolean;
  social?: Social;
  [extension: `x-${string}`]: unknown;
}

/** The fields needed by the text functions; a parsed but unchecked object works too. */
type TextFields = Pick<Metadata, "title" | "description" | "tags" | "duration_seconds" | "chapters">;

const KEY_ORDER = [
  "format_version", "kind", "producer", "created_at", "duration_seconds", "title",
  "description", "tags", "chapters", "language", "category", "playlist_id",
  "made_for_kids", "contains_synthetic_media", "social",
] as const;

/**
 * The canonical JSON object: keys in the order of SPEC section 2, then `x-` keys, and
 * nested objects in their own fixed order. The same as Python's Metadata.to_dict().
 */
export function canonical(metadata: Metadata): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  const source = metadata as unknown as Record<string, unknown>;
  for (const key of KEY_ORDER) {
    if (source[key] === undefined) continue;
    out[key] = source[key];
  }
  const producer: Producer = { name: metadata.producer.name };
  if (metadata.producer.version !== undefined) producer.version = metadata.producer.version;
  out.producer = producer;
  if (metadata.chapters !== undefined) {
    out.chapters = metadata.chapters.map((c) => ({ start_seconds: c.start_seconds, title: c.title }));
  }
  if (metadata.social !== undefined) {
    const social: Social = {};
    if (metadata.social.caption !== undefined) social.caption = metadata.social.caption;
    if (metadata.social.hashtags !== undefined) social.hashtags = [...metadata.social.hashtags];
    out.social = social;
  }
  for (const [key, value] of Object.entries(source)) {
    if (key.startsWith("x-")) out[key] = value;
  }
  return out;
}

/** The metadata.json text, canonical. Not validated; writeMetadata validates. */
export function metadataToJson(metadata: Metadata): string {
  return dumps(canonical(metadata));
}

/** Parse metadata.json text or bytes. Throws FormatError if it is not valid. */
export function parseMetadata(data: string | Uint8Array): Metadata {
  let parsed: unknown;
  try {
    parsed = loads(data);
  } catch (error) {
    throw new FormatError([issue("invalid_json", `not valid JSON: ${(error as Error).message}`, METADATA_FILE)]);
  }
  const problems = checkMetadata(parsed);
  if (problems.length) throw new FormatError(problems);
  return parsed as Metadata;
}

/** The current time in the format's RFC 3339 form, e.g. 2026-12-13T15:00:00Z. */
export function now(): string {
  return timestamp(new Date());
}

export function timestamp(date: Date): string {
  if (Number.isNaN(date.getTime())) throw new RangeError("invalid date");
  return date.toISOString().replace(/\.\d{3}Z$/, "Z");
}

/** Total tag length counted the YouTube way (SPEC 2.1). */
export function tagsLength(tags: readonly string[]): number {
  const total = tags.reduce((sum, t) => sum + codePoints(t) + (t.includes(" ") ? 2 : 0), 0);
  return total + Math.max(tags.length - 1, 0);
}

/** `M:SS`, or `H:MM:SS` for a long video; seconds rounded down (SPEC 3). */
export function chapterTime(seconds: number, longVideo: boolean): string {
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = String(total % 60).padStart(2, "0");
  if (longVideo) return `${hours}:${String(minutes).padStart(2, "0")}:${secs}`;
  return `${hours * 60 + minutes}:${secs}`;
}

/** The description sent to YouTube: `description` plus chapter lines (SPEC 3). */
export function finalDescription(metadata: TextFields): string {
  const chapters = metadata.chapters;
  if (!chapters || chapters.length === 0) return metadata.description;
  const longVideo = metadata.duration_seconds >= LONG_VIDEO_SECONDS;
  const lines = chapters.map((c) => `${chapterTime(c.start_seconds, longVideo)} ${c.title}`);
  return `${metadata.description}\n\n${lines.join("\n")}`;
}

/** The youtube.txt text (SPEC 4). */
export function youtubeTxt(metadata: TextFields): string {
  return `TITLE\n${metadata.title}\n\n`
    + `DESCRIPTION\n${finalDescription(metadata)}\n\n`
    + `TAGS\n${metadata.tags.join(", ")}\n`;
}

function chapterProblems(chapters: readonly Chapter[], duration: number): string[] {
  const problems: string[] = [];
  const starts = chapters.map((c) => c.start_seconds);
  if (starts[0] !== 0) problems.push("the first chapter must start at 0");
  starts.forEach((start, i) => {
    const end = i + 1 < starts.length ? starts[i + 1]! : duration;
    if (start >= duration) {
      problems.push(`chapter ${i + 1} starts at or after the end of the video`);
    } else if (end <= start) {
      problems.push(`chapter ${i + 2} does not start after chapter ${i + 1}`);
    } else if (end - start < MIN_CHAPTER_SECONDS) {
      problems.push(`chapter ${i + 1} lasts less than ${MIN_CHAPTER_SECONDS} seconds`);
    }
  });
  return problems;
}

/**
 * Every error in a parsed metadata.json (SPEC section 2), in a fixed order. An unknown
 * `format_version`, or a schema failure, stops the check: the other rules need a
 * well-formed object.
 */
export function checkMetadata(data: unknown, path: string = METADATA_FILE): Issue[] {
  if (isObject(data) && Object.hasOwn(data, "format_version")) {
    if (!jsonEqual(data.format_version, FORMAT_VERSION)) {
      return [issue("unsupported_format_version", `format_version ${repr(data.format_version)} is not supported`, path)];
    }
  }
  const messages = load("metadata").errors(data);
  if (messages.length) return messages.map((m) => issue("metadata_schema", m, path));

  const metadata = data as Metadata;
  const issues: Issue[] = [];
  let length = tagsLength(metadata.tags);
  if (length > MAX_TAGS_LENGTH) {
    issues.push(issue("tags_too_long", `tags total ${length} characters, over ${MAX_TAGS_LENGTH}`, path));
  }
  if (metadata.chapters !== undefined) {
    for (const problem of chapterProblems(metadata.chapters, metadata.duration_seconds)) {
      issues.push(issue("invalid_chapters", problem, path));
    }
  }
  length = codePoints(finalDescription(metadata));
  if (length > MAX_DESCRIPTION_LENGTH) {
    issues.push(issue("description_too_long",
      `description with chapter lines is ${length} characters, over ${MAX_DESCRIPTION_LENGTH}`, path));
  }
  return issues;
}
