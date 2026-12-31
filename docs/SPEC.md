# serendipity-format v1

This document defines the folder that a producer app writes for one video to be uploaded to
YouTube. The JSON Schemas in `schema/` are normative for the JSON files; this document is
normative for everything else. The key words MUST, MUST NOT, SHOULD and MAY are used as in
RFC 2119.

## 1. Content folder

One folder holds exactly one video. A vertical version or a Short of the same video is a
separate folder with `"kind": "short"`.

```
<slug>/
  video.mp4            required
  thumbnail.jpg        required for kind video, optional for kind short (or .jpeg / .png)
  metadata.json        required, upload metadata (schema/metadata.schema.json)
  youtube.txt          required, human-readable copy of metadata.json (section 4)
  captions/            optional, <language>.vtt or <language>.srt files
  source/              optional, anything the producer wants; consumers ignore it
  ready.json           required to be complete, written last (section 5)
```

Rules:

- The folder name (`<slug>`) MUST match `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`.
- No other files or folders are allowed at the top level. Hidden files (names starting
  with `.`) are ignored by consumers and MUST NOT be listed in `ready.json`.
- `video.mp4` MUST be an MP4 file accepted by YouTube.
- A folder with `"kind": "video"` MUST have exactly one thumbnail file
  (`thumbnail.jpg`, `thumbnail.jpeg` or `thumbnail.png`). A folder with `"kind": "short"`
  MAY have one and MUST NOT have more than one; without one, YouTube picks a frame.
- The thumbnail MUST be a JPEG or PNG no larger than 2 MB; 1280x720 (16:9) is
  recommended for `kind: video`, 1080x1920 for `kind: short`.
- Caption files are named after the language of the captions as a BCP 47 tag, for example
  `captions/en.vtt`, `captions/pt-BR.srt`. At most one file per language. Each file is
  uploaded as a normal caption track for its language; v1 does not distinguish subtitles
  from closed captions.
- Generator settings, logs, intermediate renders and anything else app-specific go in
  `source/`. Consumers MUST NOT read it.
- Where folders live (for example `serendipity.here/<app>/<category>/<slug>/`) is decided by
  the producers and the uploader's configuration, not by this format.

## 2. metadata.json

UTF-8 JSON object, validated by `schema/metadata.schema.json`.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `format_version` | integer, `1` | yes | Version of this format. |
| `kind` | `"video"` or `"short"` | yes | Long-form video or vertical Short. |
| `producer` | object | yes | `name` (string, required), `version` (string, optional). |
| `created_at` | RFC 3339 date-time with offset | yes | When the folder was written. |
| `duration_seconds` | number, > 0 | yes | Length of `video.mp4`, used for chapter rules and times. |
| `title` | string, 1-100 characters | yes | YouTube title. |
| `description` | string, at most 5000 characters | yes | YouTube description, without chapter lines. |
| `tags` | array of strings | yes | May be empty. Limits in 2.1. |
| `chapters` | array of `{start_seconds, title}` | no | Rules in 2.2. |
| `language` | BCP 47 tag, e.g. `"en"` | yes | Language of title and description. |
| `category` | string | no | Producer's category name; the uploader maps it to a playlist and a YouTube category. |
| `playlist_id` | string | no | Explicit YouTube playlist ID; overrides the category mapping. |
| `made_for_kids` | boolean | yes | YouTube audience setting. |
| `contains_synthetic_media` | boolean | yes | YouTube altered or synthetic content disclosure. |
| `social` | object | no | `caption` (string), `hashtags` (array of strings without `#`), for other platforms. The uploader ignores it. |
| `x-<name>` | any | no | Producer-specific data. Consumers ignore keys starting with `x-`. |

No other keys are allowed.

Scheduling (when a video goes public) is not part of the folder: it is decided by the
uploader when it runs, so a sealed folder never has to change to be rescheduled.

### 2.1 Text limits

- `title` and `description` MUST NOT contain `<` or `>`.
- Each tag MUST be 1-100 characters, without `<`, `>` or `,`.
- The total tag length MUST be at most 500, counted the way YouTube counts it: the sum of the
  tag lengths, plus 2 for each tag that contains a space (it is sent quoted), plus 1 for
  each comma between tags.
- The description including the chapter lines (section 3) MUST be at most 5000 characters.

### 2.2 Chapters

If present, `chapters` MUST have at least 3 entries, start at `0`, be in strictly increasing
order of `start_seconds`, and each chapter MUST last at least 10 seconds (until the next
chapter's start, or until `duration_seconds` for the last one). Every `start_seconds` MUST be
less than `duration_seconds`. Chapter titles MUST be 1-100
characters without `<` or `>`. These are YouTube's rules for automatic chapters.

## 3. The final YouTube description

The description sent to YouTube is built from `metadata.json`:

1. `description`, as is;
2. if `chapters` is present: a blank line, then one line per chapter, `<time> <title>`,
   where `<time>` is `M:SS`, or `H:MM:SS` when `duration_seconds` is 3600 or more. Seconds are
   rounded down.

Producers MUST NOT put chapter lines in `description` themselves.

## 4. youtube.txt

A plain-text copy of what will be uploaded, for people to read. Consumers MUST NOT read it;
`metadata.json` is the only source. The libraries generate it from `metadata.json`:

```
TITLE
<title>

DESCRIPTION
<final description, section 3>

TAGS
<tag>, <tag>, ...
```

Sections are separated by one blank line. The file ends with a single newline after the
tags line, which is empty when there are no tags. Lines end with `\n`. If `metadata.json` and
`youtube.txt` disagree, `metadata.json` wins. A validator SHOULD report the difference as a
warning (`youtube_txt_mismatch`), not as an error: the folder stays valid.

## 5. ready.json: the folder is complete

A folder without `ready.json` is incomplete: consumers MUST NOT upload it, and it may still
be in the middle of being written or copied.

`ready.json` is written last, by whatever step makes the folder final on the machine where it
will be uploaded (typically the copy from the render server). It is validated by
`schema/ready.schema.json` and lists every file of the folder except `ready.json` itself,
hidden files and anything under `source/`, with its size and SHA-256:

```json
{
  "format_version": 1,
  "sealed_at": "2026-12-13T15:00:00Z",
  "files": [
    {"path": "metadata.json", "size": 812, "sha256": "..."},
    {"path": "video.mp4", "size": 104857600, "sha256": "..."}
  ]
}
```

- `path` uses `/` as separator and is relative to the folder.
- A consumer MUST check that the listed files exist with the listed size, and that no other
  files (outside `source/`) are present. It SHOULD check the SHA-256 before uploading.
- Changing any listed file after sealing makes the folder invalid until it is sealed again.

### 5.1 Changing a sealed folder

A sealed folder may be changed afterwards (a new thumbnail, a corrected title), as long as
it is checked and sealed again:

1. Remove `ready.json` first, so that the folder counts as unfinished while it changes.
2. Make the change. The folder must still follow every rule of this document: for example,
   a replaced thumbnail replaces the old file, and a `video` keeps exactly one thumbnail.
   If `metadata.json` changes, write it with the libraries, so that `youtube.txt` matches.
3. Validate the folder. Every error other than `not_ready` must be gone.
4. Seal it again. `sealed_at` becomes the time of the new seal.

A changed folder that is not sealed again is invalid, and consumers MUST NOT upload it. The
libraries' `seal` refuses a folder with errors and replaces an existing `ready.json`.

Sealing again does not change a video that is already online. How a consumer treats a
folder that it has already uploaded and that was sealed again is the consumer's choice.

## 6. Versioning

- `format_version` changes only for incompatible changes. A consumer MUST reject a folder with
  a `format_version` it does not know.
- Compatible additions (new optional fields) are released as new minor versions of the
  libraries and do not change `format_version`.
- The libraries are tagged `vMAJOR.MINOR.PATCH`; producers pin a tag.

## 7. channel.md: the channel and playlist of a folder tree

Optional. A file named `channel.md` says which YouTube channel and playlist the videos of a
folder tree go to. It is needed only where they differ from the consumer's defaults. It
belongs in a folder that holds content folders, never inside a content folder: there it is an
unexpected file (section 1).

```
channel: @SomeHandle
playlist: PLxxxxxxxxxxxxxxxx
```

### 7.1 The file

- UTF-8 text without a byte order mark. The name is exactly `channel.md`, in lower case.
- Each line is `channel: <handle>` or `playlist: <ID or link>`. Both are optional, in any
  order, each at most once. Blank lines, and spaces or tabs around a key or a value, are
  ignored. Nothing else is allowed: no headings and no comments.
- The channel is a handle: `@` and 3 to 30 characters, without spaces, invisible characters
  or ASCII punctuation other than `.`, `_` and `-`.
- The playlist is an ID (10 to 64 letters, digits, `_` or `-`), or a `youtube.com` or
  `youtu.be` link with that ID in `list=`.
- Anything else is an error (`invalid_channel_file`), never ignored: a typing mistake must
  not send a video to the wrong channel.

### 7.2 Which file applies

- A `channel.md` applies to its own folder and to every folder below it.
- Files are read from a root folder down to the content folder. A deeper file overrides a
  higher one, line by line.
- One exception: a file that names a channel other than the one inherited from above, or
  names one where none is inherited, drops the inherited playlist, because a playlist belongs
  to one channel. Handles are compared without regard to upper or lower case.
- Where no file names a channel or a playlist, the consumer's own default applies.

### 7.3 Consumers

- The root MUST be a fixed folder, the same on every run, not the path chosen for one run.
  Otherwise uploading a single folder would miss the files above it.
- A consumer MUST NOT upload a content folder if any `channel.md` from the root down to it is
  invalid.
- `playlist_id` in `metadata.json` is about one video and takes precedence over `channel.md`.
- A consumer's default playlist belongs to its default channel. It MUST NOT be used for a
  video that `channel.md` sends to another channel.
