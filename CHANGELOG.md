# Changelog

Library versions follow [Semantic Versioning](https://semver.org/); tags are
`vMAJOR.MINOR.PATCH`. `format_version` changes only for incompatible format changes
(`docs/SPEC.md` section 6).

## Unreleased

### Marketing tool (0.3.0)

- `suggest FOLDER` shows titles and tags from an AI model, `apply` uses the chosen ones.
  A second request checks the titles and leaves out those that say more than the video does.
- `thumbnails FOLDER` makes three thumbnails with different words, and
  `apply --thumbnail N` uses one. It needs Pillow (the `thumbnails` extra).
- `restore` puts back the title, description and tags; `--only` limits it to one of them.

Action for the apps: none.

## 1.1.0 - 2026-12-31

Format: still `format_version: 1`.

### Format

- SPEC 5.1: a sealed folder may be changed afterwards, if it is checked and sealed again.
  No change to the schemas, the libraries or `format_version`.
- SPEC 7: an optional `channel.md` in a folder above the videos chooses the YouTube channel
  and playlist of that folder tree. Content folders and `format_version` do not change.

### Libraries

- Python and Node: `read_channel_file` / `readChannelFile`, `resolve_channel` /
  `resolveChannel`, `write_channel_file` / `writeChannelFile`, and the error code
  `invalid_channel_file`.

### Marketing tool

- New separate package in `marketing/`: `serendipity-marketing improve FOLDER` rewrites the
  description with an AI model, `restore` puts the original back. The libraries are
  unchanged.

Action for the apps: myvideo-uploader, to read `channel.md`. The producers: none, unless they
want to write the file.

## 1.0.0 - 2026-12-13

First release. Format: `format_version: 1`.

### Format

- One folder per video: `video.mp4`, `metadata.json`, `youtube.txt`, a thumbnail (required
  for `kind: video`, optional for `kind: short`), optional `captions/` and `source/`, and
  `ready.json` written last with the size and SHA-256 of every file.
- `metadata.json` validated by `schema/metadata.schema.json`, plus the rules a schema
  cannot express: total tag length (YouTube counting), chapters (from 0, at least 10 s
  each, within the video), description of at most 5000 characters including chapter
  lines.
- `youtube.txt` is a generated copy for people; a difference is a warning, not an error.
- Scheduling is not part of the folder; captions have no kind.
- Issue codes shared by both libraries, each covered by an example folder.

### Libraries

- Python 3.11+ (`python/`) and Node 18+ (repository root), both without runtime
  dependencies: `validate`, `verify`, `seal`, `write_metadata` / `writeMetadata`, the
  metadata model, `final_description` / `finalDescription`, `youtube_txt` / `youtubeTxt`,
  and a `validate|seal` command line.
- Both report the same codes and write byte-identical `metadata.json`, `youtube.txt` and
  `ready.json`, checked by a parity test in CI.
