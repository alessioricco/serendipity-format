# Producers: what they write today, and how they migrate

Survey done on 2026-12-13 by reading each repository. Paths are relative to each app's own
repository. All three render on a remote GPU server and copy the results to the Mac over SSH,
where the uploader picks them up. None of them marks a folder as finished on the Mac.

## AIVideoStudio (Python 3.12, uv, package `aivs`)

Today:

- Export written by `Production.run` in `src/aivs/pipeline/production.py` to
  `exports/vNNNN/` on the server; `scripts/pull_videos.sh` (rsync over SSH) copies the
  latest undelivered export to `<video dir>/<project-id>/` on the Mac.
- Files: `video.mp4` (16:9), `youtube.json`, `youtube.txt`, `youtube.md`, `subtitles.srt`,
  `subtitles.vtt`. A vertical version is delivered into the same folder:
  `video-vertical.mp4`, `social.json`, `social.txt`, `subtitles-vertical.{srt,vtt}`.
- `youtube.json`: `title`, `description` (no chapters), `tags`, `chapters`
  (`[{start_seconds, title}]`, already following YouTube's rules), `visibility: private`.
  `social.json`: `caption`, `hashtags`, `shorts_title`, `visibility`.
- `youtube.txt` already uses TITLE / DESCRIPTION / TAGS sections, with chapter lines in the
  description.
- Language exists only in the undelivered manifest (`avm.json`, `project.language`).
- No thumbnail (open item in its own TODO). Metadata written by an LLM step
  (`agents/publishing.py`).
- Writes in place; re-exports overwrite; no completion marker on the Mac.

Migration:

- Write `metadata.json` with the library from the existing YouTube data, adding `language`,
  `duration_seconds`, `kind: video`, `contains_synthetic_media` (likely true for AI video).
- Deliver the vertical version as its own folder (`kind: short`), with `social` for the
  caption/hashtags and `shorts_title` as `title`.
- Captions to `captions/<lang>.vtt` (and/or `.srt`).
- Produce a thumbnail for the long video (the only real gap). The vertical Short may go
  without one.
- Keep `youtube.md` and anything else in `source/`.
- Seal with `ready.json` at the end of `pull_videos.sh`, after the copy is verified.

## Farbound (Bash + stdlib-only Python 3 scripts + Node ESM recorder in Docker)

Today:

- Takes recorded on the server; `tools/record/rec.sh finish` fetches each file to
  `<file>.part`, checks SHA-256, renames it into place, then runs
  `python3 tools/youtube/take.py <folder>` to write the texts.
- Files: `<take>-<height>p<fps>.mp4`, `setup.json` (recorder settings, not upload
  metadata), `youtube.txt`, `thumbnail.jpg`, and `NOTE.txt` when the texts are incomplete.
  The nightly path (`tools/youtube/package.py`) writes `<name>.mp4` without `setup.json`.
- `youtube.txt`: TITLE / DESCRIPTION / TAGS sections, template-based (no runtime LLM);
  description sections with emoji headers and links; titles capped at 100, tags at 500.
- Thumbnail: best of 15 frames scored with ffmpeg signalstats, 1280x720.
- Shorts go to a separate `shorts/<take>-NN-<planet>/` folder with `cover.jpg`,
  `sheet.jpg`, `spot.json`, `post.txt`.
- No captions files, no chapters.
- No Python packaging (`pyproject.toml`/`requirements.txt` absent).

Migration:

- Add packaging for the Python scripts (a minimal `pyproject.toml` or a
  `requirements.txt` with the git URL), or vendor a pinned copy of the Python package.
- `take.py` / `package.py` write `metadata.json` through the library (which also writes
  `youtube.txt`); `NOTE.txt` becomes "do not seal" instead.
- `setup.json` moves to `source/setup.json`; the video is renamed `video.mp4`.
- Shorts: same standard with `kind: short`; `cover.jpg` becomes the thumbnail, the rest goes
  to `source/`.
- `rec.sh finish` calls seal as its last step.

## procedural-ambient-audio-engine (TypeScript, ESM, Node 22, Vite)

Today:

- Writer: `renderRandomVideos()` and `renderForYoutube()` in `src/cli/render.ts`; server
  scripts in `tools/render/`; `tools/render/rec.sh` copies `*.mp4|*.json|*.jpg|*.txt` with
  `rsync --partial` and routes them by prefix to `ambient/`, `xmas/`, `lounge/`, `santa/`,
  `santa-short/`, `shorts/`.
- Files: `<prefix>-<id>.{mp4,json,jpg,txt}` or `<take>.{mp4,json,jpg,txt}`.
- `.txt`: free text, `<title>\n\n<description>\n\nTags: <tags>`; chapters as `H:MM:SS`
  lines inside the description for sessions with mood changes. Templates, no LLM.
- `.json`: generator settings and render stats only (seed, preset, visual, video...), no
  upload metadata. It can be fed back to re-render.
- Thumbnail: frame at 40 % of the video, 1280x720. Santa shorts: portrait frame.
- No captions, no queue, no scheduling, no completion marker.

Migration:

- Use the Node package (ESM with type declarations, installed from git, with a `prepare`
  build if needed) to write `metadata.json`, with chapters as structured data instead of
  lines in the description.
- Settings JSON moves to `source/settings.json`; files renamed `video.mp4`,
  `thumbnail.jpg`.
- `rec.sh` (or a Node step after it) seals the folder.
- Shorts folders follow the same standard with `kind: short`.

## Consumer: myvideo-uploader

- Today it accepts any folder with exactly one `.mp4`, one `.txt`, one image and at most one
  `.json` (loose rules, any file names), parses TITLE / DESCRIPTION / TAGS text, and treats
  the JSON as optional overrides.
- Migration: depend on the Python package; when a folder has `metadata.json` with
  `format_version`, require a valid seal and use `metadata.json` only; keep the loose rules
  with a warning for legacy folders until every producer has migrated; then remove them.
- Also gains: chapters, captions upload, Shorts handling, `language`, `contains_synthetic_media`.
