# Producers and the uploader: how they use the format

All four apps use format v1, pinned to `v1.0.0`. This page says what each one writes or
reads. Paths are relative to each app's own repository. Checked on 2026-12-28.

The three producers render on a remote GPU server and copy the results to the Mac. Each
folder is sealed on the Mac, after the copy is verified, never on the server. A folder that
fails to seal stays unsealed, and the uploader skips it. To change a folder after it is
sealed, follow SPEC 5.1: remove `ready.json`, change, validate, seal again.

## Audience and AI disclosure (decided by the owner, 2026-12-13)

`made_for_kids` and `contains_synthetic_media` are settings of each producer app, kept in
its own configuration and passed explicitly every time it builds `metadata.json`. The
libraries have no default for them, on purpose. The uploader never overrides them for v1
folders.

| App | `made_for_kids` | `contains_synthetic_media` | Where |
|---|---|---|---|
| AIVideoStudio | `false` | `true` (AI-generated video) | `src/aivs/defaults.py` |
| Farbound | `false` | `false` | `tools/youtube/settings.json` |
| procedural-ambient-audio-engine | `false` | `false` | `PUBLISHING_SETTINGS` in `src/cli/delivery.ts` |

No app makes videos for kids.

## AIVideoStudio (Python 3.12, uv, package `aivs`)

- Library: installed from git, pinned to `v1.0.0` in `pyproject.toml`.
- Writer: `src/aivs/pipeline/package.py` turns an export into a folder. `metadata.json` and
  `youtube.txt` are written with the library from the publishing step's text; tags are
  trimmed to fit 500 characters first.
- Two folders per export: `<project>/` (`kind: video`) and `<project>-short/`
  (`kind: short`, title from the Short title, caption and hashtags under `social`).
- Thumbnail: `thumbnail.jpg`, a frame chosen from the thumbnail brief's scene, for the 16:9
  video only. The Short has none.
- Captions: `captions/<lang>.vtt`. The SRT, QC report, stems, `avm.json`, `youtube.md` and
  the thumbnail brief go to `source/`.
- Category: from the project's publishing settings, when set.
- Sealing: `scripts/pull_videos.sh` removes any old `ready.json`, copies, checks the
  video's SHA-256, then seals. Only after sealing does the server mark the export delivered
  and free its copy of the media.

## Farbound (Bash + stdlib-only Python scripts + Node recorder in Docker)

- Library: vendored in `tools/vendor/serendipity_format` (copied from `v1.0.0`, with a
  `VERSION` file), refreshed only by `tools/vendor/update_serendipity_format.sh`. The
  scripts stay stdlib-only and check that `python3` is 3.11 or newer.
- Writer: `tools/youtube/v1.py` is the shared part (settings, tag trimming, write, note,
  seal). `take.py` (recorded takes), `package.py` (nightly videos) and `package_short.py`
  (Shorts, `kind: short`, caption and hashtags under `social`) all write v1 folders.
- Files: `video.mp4`, `thumbnail.jpg` (best of 15 scored frames), `metadata.json`,
  `youtube.txt`. `setup.json` and Farbound's other files go to `source/`.
- Category: `alien` for every video.
- Sealing: `rec.sh finish` fetches the video, then the folder is sealed once its texts are
  complete. With texts missing it stays unsealed, and `source/NOTE.txt` says why.
- The 11 folders made before the switch were converted with a one-off script and sealed.

## procedural-ambient-audio-engine (TypeScript, ESM, Node 22, Vite)

- Library: the Node package, installed from git, pinned to `#v1.0.0` in `package.json`.
  Only the CLI imports it; the engine's own entries don't.
- Writer: `src/cli/delivery.ts` builds `metadata.json` from what the render describes and
  writes it with the library, with chapters as structured data (left out when a session
  can't meet YouTube's rules). An invalid folder fails the render at once.
- Files: `video.mp4`, `thumbnail.jpg`, `metadata.json`, `youtube.txt`; the render settings
  and audio go to `source/`.
- Category: the bundle (`ambient`, `xmas`, `lounge`, `santa`, `santa-short`, `shorts`,
  `wellness`). `tools/render/rec.sh` routes each folder to the matching place on the Mac.
- Sealing: the render server never seals (`--no-seal`). `rec.sh finish` copies the folder,
  checks every file's size, then seals it with the package's CLI.

## Consumer: myvideo-uploader (Python 3.11+, typer, pydantic)

- Library: installed from git, pinned to `v1.0.0` in `pyproject.toml`.
- A folder whose `metadata.json` has `format_version` is a v1 folder. It is checked with
  the library; an unsealed one is skipped without failing the run. The seal is checked
  again right before upload.
- Metadata comes from `metadata.json` only: no LLM and no rewriting. The description is
  `final_description` (with chapter lines). `made_for_kids` and `contains_synthetic_media`
  are sent as written. A Short may have no thumbnail. `youtube.txt` and `source/` are never
  read.
- An uploaded folder is recognised by its path or by the hash of `ready.json`, so a folder
  sealed again in place is not uploaded twice.
- Captions are not uploaded yet: they wait for the YouTube API audit.
- Legacy folders (loose files, no `metadata.json`) still work, with a deprecation warning.
