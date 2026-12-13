# Producers: what they write today, and how they migrate

Survey done on 2026-12-13 by reading each repository, and checked again the same day while
writing the integration plans. Paths are relative to each app's own repository. All three
render on a remote GPU server and copy the results to the Mac over SSH, where the uploader
picks them up. None of them marks a folder as finished on the Mac.

## Audience and AI disclosure (decided by the owner, 2026-12-13)

`made_for_kids` and `contains_synthetic_media` are settings of each producer app, kept in
its own configuration and passed explicitly every time it builds `metadata.json`. The
libraries have no default for them, on purpose. The uploader never overrides them for v1
folders.

| App | `made_for_kids` | `contains_synthetic_media` |
|---|---|---|
| AIVideoStudio | `false` | `true` (AI-generated video) |
| Farbound | `false` | `false` |
| procedural-ambient-audio-engine | `false` | `false` |

No app makes videos for kids.

## AIVideoStudio (Python 3.12, uv, package `aivs`)

Today:

- Export written by `Production.run` in `src/aivs/pipeline/production.py` to
  `exports/vNNNN/` on the server; `scripts/pull_videos.sh` (rsync over SSH) copies the
  latest undelivered export to `<video dir>/<project-id>/` on the Mac, checks the video's
  SHA-256, then marks the export delivered on the server.
- Files: `video.mp4` (16:9), `youtube.json`, `youtube.txt`, `youtube.md`, `subtitles.srt`,
  `subtitles.vtt`, plus `qc-report.{json,md}`, `voice_stem.wav`, `music_stem.wav` and
  `avm.json`. The vertical version is a separate export (`vertical`), which
  `pull_videos.sh` copies into the same Mac folder with a suffix: `video-vertical.mp4`,
  `social.json`, `social.txt`, `subtitles-vertical.{srt,vtt}`.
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
- Captions to `captions/<lang>.vtt` or `.srt`: one file per language, so one of the two
  formats it makes today.
- Produce a thumbnail for the long video (the only real gap). The vertical Short may go
  without one.
- Keep `youtube.md`, QC reports, stems, `avm.json` and anything else in `source/`.
- Seal with `ready.json` at the end of `pull_videos.sh`, after the copy is verified, and
  mark the export delivered only after sealing.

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
- `take.py` reads `setup.json` and counts `*/setup.json` in the parent folder to rotate
  titles.
- Nightly recordings put a bare video on the Mac; `tools/youtube/package.py` then makes
  its folder, texts and thumbnail.
- Shorts: `tools/youtube/package_short.py` makes a separate `shorts/<take>-NN-<planet>/`
  folder with the mp4, `cover.jpg` (1080x1920), `sheet.jpg`, `spot.json`, `post.txt`.
- No captions files, no chapters.
- No Python packaging (`pyproject.toml`/`requirements.txt` absent); scripts run with the
  plain `python3`, while the library needs Python 3.11+.

Migration:

- Add packaging for the Python scripts (a minimal `pyproject.toml` or a
  `requirements.txt` with the git URL), or vendor a pinned copy of the Python package
  (stdlib-only, so a copied folder works), and run the scripts with Python 3.11+.
- `take.py` / `package.py` write `metadata.json` through the library (which also writes
  `youtube.txt`); when texts are incomplete the folder is not sealed, and the note goes to
  `source/NOTE.txt` (a top-level `NOTE.txt` would make the folder invalid).
- `setup.json` moves to `source/setup.json` (the title rotation must look there); the video
  is renamed `video.mp4`.
- Shorts (`package_short.py`): same standard with `kind: short`; `cover.jpg` becomes the
  thumbnail, `sheet.jpg`, `spot.json` and `post.txt` go to `source/`.
- `rec.sh finish` calls seal as its last step.

## procedural-ambient-audio-engine (TypeScript, ESM, Node 22, Vite)

Today:

- Writer: `renderRandomVideos()` and `renderForYoutube()` in `src/cli/render.ts`; server
  scripts in `tools/render/`; `tools/render/rec.sh` copies `*.mp4|*.json|*.jpg|*.txt` with
  `rsync --partial` and routes them by prefix to `ambient/`, `xmas/`, `lounge/`, `santa/`,
  `santa-short/`, `shorts/`.
- Files: `<prefix>-<id>.{mp4,json,jpg,txt}` or `<take>.{mp4,json,jpg,txt}`.
- `.txt`: free text, `<title>\n\n<description>\n\nTags: <tags>`; chapters as `H:MM:SS`
  lines inside the description for sessions with mood changes, built by
  `describeRandomVideo()` in `src/video/random.ts`. Templates, no LLM.
- `rec.sh finish` copies file by file (`rsync --partial`, `--append` on resume, size check)
  into `<category>/<id>/` on the Mac.
- `.json`: generator settings and render stats only (seed, preset, visual, video...), no
  upload metadata. It can be fed back to re-render.
- Thumbnail: frame at 40 % of the video, 1280x720. Santa shorts: portrait frame.
- No captions, no queue, no scheduling, no completion marker.

Migration:

- Use the Node package (ESM with type declarations, installed from git; it builds itself
  with `prepare`) to write `metadata.json`, with chapters as structured data instead of
  lines in the description. Omit chapters when a session cannot meet YouTube's rules
  (at least 3, each at least 10 s).
- Settings JSON moves to `source/settings.json`; files renamed `video.mp4`,
  `thumbnail.jpg`.
- `rec.sh finish` deletes `ready.json` before a re-copy and seals the folder as its last
  step, after every file is complete.
- Shorts folders follow the same standard with `kind: short`.

## Consumer: myvideo-uploader

- Today it accepts any folder with exactly one `.mp4`, one `.txt`, one image and at most one
  `.json` (loose rules, any file names), parses TITLE / DESCRIPTION / TAGS text or asks an
  LLM provider, and treats the JSON as optional overrides (including `publish_at`). Its
  upload plan requires a text file and a thumbnail.
- Migration: depend on the Python package; when a folder has `metadata.json` with
  `format_version`, require a valid seal and use `metadata.json` only; keep the loose rules
  with a warning for legacy folders until every producer has migrated; then remove them.
- For v1 folders: no LLM and no shortening (the producer's text is final), description from
  `final_description`, fingerprint from `ready.json`, a `verify` just before uploading,
  optional thumbnail for Shorts, scheduling only from `--publish-at`, and no descent into
  `source/` or `captions/` when discovering folders.
- Also gains: chapters, captions upload (needs the `youtube.force-ssl` OAuth scope),
  Shorts handling, `language`, `contains_synthetic_media`.
