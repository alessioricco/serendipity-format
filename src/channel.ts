/** channel.md: the YouTube channel and playlist of a folder tree (SPEC section 7). */

import { existsSync, mkdirSync, readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { isAbsolute, join, relative, sep } from "node:path";

import { FormatError, issue } from "./issues.js";
import { writeAtomic } from "./json.js";

export const CHANNEL_FILE = "channel.md";

// Explicit character sets, the same in both libraries: \s and \w differ between Python and
// ECMA-262. A handle may use any script, but no spaces, invisible characters or ASCII
// punctuation other than . _ -
const HANDLE =
  /^@[^\x00-,\/:-@\[-\^`{-\xa0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u206f\u3000\ud800-\udfff\ufeff]{3,30}$/u;
const PLAYLIST_ID = /^[A-Za-z0-9_-]{10,64}$/;
const PLAYLIST_LINK =
  /^https?:\/\/(?:(?:www\.|m\.|music\.)?youtube\.com|youtu\.be)\/[^?#]*\?(?:[^#]*&)?list=([A-Za-z0-9_-]{10,64})(?:[&#][^\n]*)?$/;
// Keeps a BOM, so that the first line is reported as bad.
const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });

/** The content of one channel.md. null: the file does not say. */
export interface ChannelFile {
  channel: string | null;
  playlist_id: string | null;
}

/**
 * Where a folder goes. null: no channel.md says, so the consumer's default applies.
 * `channel_file` and `playlist_file` are the files that decided, relative to the root.
 */
export interface ChannelTarget extends ChannelFile {
  channel_file: string | null;
  playlist_file: string | null;
}

const invalid = (message: string, path: string) => issue("invalid_channel_file", message, path);
const strip = (text: string) => text.replace(/^[ \t\r]+|[ \t\r]+$/g, "");

function playlistId(value: string): string | null {
  return PLAYLIST_ID.test(value) ? value : PLAYLIST_LINK.exec(value)?.[1] ?? null;
}

function parse(data: Uint8Array, path: string): ChannelFile {
  let text: string;
  try {
    text = decoder.decode(data);
  } catch {
    throw new FormatError([invalid("not valid UTF-8", path)]);
  }
  const problems: string[] = [];
  const found = new Map<string, string>();
  for (const [index, raw] of text.split("\n").entries()) {
    const line = strip(raw);
    if (!line) continue;
    const number = index + 1;
    const colon = line.indexOf(":");
    const key = colon < 0 ? "" : strip(line.slice(0, colon));
    const value = strip(line.slice(colon + 1));
    if (key !== "channel" && key !== "playlist") {
      problems.push(`line ${number}: must be 'channel: @handle' or 'playlist: ID or link'`);
    } else if (found.has(key)) {
      problems.push(`line ${number}: second ${key} line`);
    } else {
      found.set(key, value);
      if (key === "channel" && !HANDLE.test(value)) {
        problems.push(`line ${number}: the channel must be a handle such as @SomeHandle`);
      }
      if (key === "playlist" && playlistId(value) === null) {
        problems.push(`line ${number}: not a YouTube playlist ID or link`);
      }
    }
  }
  if (problems.length) throw new FormatError(problems.map((p) => invalid(p, path)));
  const playlist = found.get("playlist");
  return {
    channel: found.get("channel") ?? null,
    playlist_id: playlist === undefined ? null : playlistId(playlist),
  };
}

function read(directory: string, path: string): ChannelFile | null {
  // Look at the names: Channel.md is found on a Mac but silently missed on Linux.
  const names = readdirSync(directory).filter((n) => n.toLowerCase() === CHANNEL_FILE).sort();
  for (const name of names) {
    if (name !== CHANNEL_FILE) {
      throw new FormatError([invalid(`${name} must be named ${CHANNEL_FILE}, in lower case`, path)]);
    }
  }
  if (!names.length) return null;
  const file = join(directory, CHANNEL_FILE);
  if (!statSync(file, { throwIfNoEntry: false })?.isFile()) {
    throw new FormatError([invalid("not a file", path)]);
  }
  return parse(readFileSync(file), path);
}

function directoryPath(folder: string): string {
  let path: string | undefined;
  try {
    path = realpathSync(folder);
  } catch {
    // reported below
  }
  if (path === undefined || !statSync(path).isDirectory()) throw new Error(`not a folder: ${folder}`);
  return path;
}

/**
 * The channel.md directly in `folder`, or null if there is none.
 * Throws FormatError if any line is bad: a mistake must never send a video elsewhere.
 */
export function readChannelFile(folder: string): ChannelFile | null {
  return read(directoryPath(folder), CHANNEL_FILE);
}

/**
 * The channel and playlist of `folder`, from the channel.md files of `root` down to it.
 *
 * A deeper file overrides a higher one, line by line; but naming another channel drops the
 * playlist from above, because a playlist belongs to one channel. `root` must be the same
 * fixed folder on every run, not the path chosen for one run. Throws FormatError if any file
 * on the way is bad, Error if `folder` is not inside `root`.
 */
export function resolveChannel(folder: string, root: string): ChannelTarget {
  const top = directoryPath(root);
  const inside = relative(top, directoryPath(folder));
  const parts = inside === "" ? [] : inside.split(sep);
  if (parts[0] === ".." || isAbsolute(inside)) throw new Error(`${folder} is not inside ${root}`);

  const target: ChannelTarget = { channel: null, playlist_id: null, channel_file: null, playlist_file: null };
  for (let depth = 0; depth <= parts.length; depth++) {
    const above = parts.slice(0, depth);
    const path = [...above, CHANNEL_FILE].join("/");
    const found = read(join(top, ...above), path);
    if (!found) continue;
    if (found.channel !== null) {
      if (found.channel.toLowerCase() !== target.channel?.toLowerCase()) {
        target.playlist_id = target.playlist_file = null;
      }
      target.channel = found.channel;
      target.channel_file = path;
    }
    if (found.playlist_id !== null) {
      target.playlist_id = found.playlist_id;
      target.playlist_file = path;
    }
  }
  return target;
}

/**
 * Write channel.md in `folder`, creating the folder if needed and replacing the file.
 *
 * `playlist` is an ID or a link; the ID is written. Throws FormatError, and writes nothing,
 * if a value is bad, if both are missing, or if `folder` is a video folder.
 */
export function writeChannelFile(folder: string,
                                 { channel, playlist }: { channel?: string | null; playlist?: string | null }): void {
  const lines: string[] = [];
  if (channel != null) lines.push(`channel: ${channel}`);
  if (playlist != null) lines.push(`playlist: ${playlistId(playlist) ?? playlist}`);
  if (!lines.length) throw new FormatError([invalid("needs a channel or a playlist", CHANNEL_FILE)]);
  const text = lines.join("\n") + "\n";
  const written = parse(new TextEncoder().encode(text), CHANNEL_FILE);
  if (written.channel !== (channel ?? null)
      || written.playlist_id !== (playlist == null ? null : playlistId(playlist))) {
    throw new FormatError([invalid("a value has extra spaces or line breaks", CHANNEL_FILE)]);
  }
  if (existsSync(join(folder, "metadata.json"))) {
    const message = "not allowed in a video folder; put it in a folder above";
    throw new FormatError([issue("unexpected_file", message, CHANNEL_FILE)]);
  }
  mkdirSync(folder, { recursive: true });
  writeAtomic(join(folder, CHANNEL_FILE), text);
}
