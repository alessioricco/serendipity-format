# TODO

## 1. Finish the v1 spec

- [x] Decide the open questions with the owner (2026-12-13): thumbnail required only for
  `kind: video`; no `publish_at` in metadata; no caption kind; `youtube.txt` mismatch is a
  warning. See `docs/HANDOVER.md`.
- [x] Add examples for `invalid_json`, `ready_schema`, `description_too_long`,
  `invalid_folder_name`.
- [x] Merge `spec/v1-draft`.

## 2. Python package (`python/`)

- [x] Package `serendipity_format`, Python 3.11+, stdlib only, `pyproject.toml` installable
  with `#subdirectory=python`.
- [x] `validate(folder) -> list[Issue]` with the error codes in `docs/HANDOVER.md`.
- [x] Metadata model (dataclasses) with `to_json` / `from_json`.
- [x] `final_description(metadata)` (SPEC section 3) and `youtube_txt(metadata)` (section 4).
- [x] `write_metadata(folder, metadata)` writing `metadata.json` and `youtube.txt`.
- [x] `seal(folder)` writing `ready.json`; `verify(folder, checksums=True)`.
- [x] Small CLI: `python -m serendipity_format validate|seal PATH`.
- [x] Tests run every folder in `examples/` and assert the expected error code, or the
  expected warning code from `expected-warning.txt`.
- [x] Merge `python/package`.

## 3. Node package (repository root)

- [x] `package.json` (ESM, `exports`, `types`, `prepare` build), `src/*.ts`, zero runtime
  dependencies, Node 18+.
- [x] Same API as Python: `validate`, `writeMetadata`, `seal`, `verify`, `finalDescription`,
  `youtubeTxt`, same error codes.
- [x] Tests against `examples/` (node:test).
- [x] A small CLI (`npx serendipity-format validate|seal PATH`).
- [x] Parity test: both libraries on the same edge cases (`test/parity.test.mjs`).
- [x] Merge `node/package`.

## 4. Quality and release

- [x] GitHub Actions (`.github/workflows/ci.yml`): examples match the generator, schema
  check, Python tests on the installed package (3.11 and latest), Node tests (18, 22,
  current) with the parity test required.
- [x] License: Apache-2.0 (`LICENSE`; `python/LICENSE` is a symlink so the wheel ships it).
- [x] `CHANGELOG.md`; tag `v1.0.0`.

## 5. Adoption (in the other repositories, one PR each)

- [x] myvideo-uploader: read sealed v1 folders; keep legacy folders with a warning
  (its PR #9, pinned to `v1.0.0`).
- [x] AIVideoStudio: `metadata.json`, separate vertical folder, captions, thumbnail, seal
  (its PR #1, pinned to `v1.0.0`).
- [x] Farbound: library vendored (not packaged), `metadata.json`, `source/setup.json`,
  `video.mp4`, seal (merged to its `main`, `v1.0.0`).
- [x] procedural-ambient-audio-engine: Node package, structured chapters, `source/`, seal
  (merged to its `main`, pinned to `v1.0.0`).

## Later (not v1)

Marketing layer: see `docs/MARKETING.md`. Decide first:

- [x] Seal point: reopen and seal again (B, SPEC 5.1).
- [x] Where it lives: `marketing/` in this repository, its own package (2026-12-31).
- [x] LLM provider: any OpenAI-style chat server, set in a local `.env`.
- [x] Which feature goes first: the description.
- [x] Approval: a person always reads the text and seals. No automatic mode for now; look
  again after about ten real videos (2026-12-31).

Then:

- [x] Description improved with an AI model (`marketing/`, `improve` and `restore`).
- [x] Try it with a real AI server, on example folders.
- [x] Try it on a real video folder (2026-12-31).
- [x] Title and tag suggestions within the limits (`suggest` and `apply`); nothing changes
  without a person's choice.
- [x] Try titles on a real video folder. Two of five went too far, so a second AI request
  now checks them (2026-12-31).
- [x] Text on the thumbnail (`thumbnails`): three versions for YouTube's A/B test, in the
  look the owner chose for the ambient videos.
- [ ] Try the thumbnails on a real ambient video.
- [ ] A look for the explainer videos, whose frames already have text.
- [x] `channel.md`: choose the YouTube channel and playlist for a folder tree (SPEC 7), with
  functions to read, resolve and write it in both libraries.
- [x] Release it as `v1.1.0`.
- [ ] The uploader reads `channel.md` (in its own repository).
- [ ] Frame scoring like Farbound's, to choose the picture for the thumbnail.
- [ ] Queue file: which sealed folders to upload, when, to which channel.
