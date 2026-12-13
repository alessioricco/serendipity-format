# TODO

## 1. Finish the v1 spec

- [ ] Decide the open questions in `docs/SPEC.md` section 7 with the owner:
  - thumbnail required? (AIVideoStudio has none yet)
  - `publish_at` in metadata or only in the uploader's run?
  - caption `kind` (subtitles vs closed captions)?
- [ ] Decide whether `youtube.txt` must match `metadata.json` exactly (error) or only
  warn when it differs.
- [ ] Add examples for `invalid_json`, `ready_schema`, `description_too_long`,
  `invalid_folder_name`.
- [ ] Merge `spec/v1-draft`.

## 2. Python package (`python/`)

- [ ] Package `serendipity_format`, Python 3.11+, stdlib only, `pyproject.toml` installable
  with `#subdirectory=python`.
- [ ] `validate(folder) -> list[Issue]` with the error codes in `docs/HANDOVER.md`.
- [ ] Metadata model (dataclasses) with `to_json` / `from_json`.
- [ ] `final_description(metadata)` (SPEC section 3) and `youtube_txt(metadata)` (section 4).
- [ ] `write_metadata(folder, metadata)` writing `metadata.json` and `youtube.txt`.
- [ ] `seal(folder)` writing `ready.json`; `verify(folder, checksums=True)`.
- [ ] Small CLI: `python -m serendipity_format validate|seal PATH`.
- [ ] Tests run every folder in `examples/` and assert the expected code.

## 3. Node package (repository root)

- [ ] `package.json` (ESM, `exports`, `types`, `prepare` build), `src/*.ts`, zero runtime
  dependencies, Node 18+.
- [ ] Same API as Python: `validate`, `writeMetadata`, `seal`, `verify`, `finalDescription`,
  `youtubeTxt`, same error codes.
- [ ] Tests against `examples/` (node:test).
- [ ] A small CLI (`npx serendipity-format validate|seal PATH`).

## 4. Quality and release

- [ ] GitHub Actions: schema check, Python tests, Node tests, a parity test that both
  libraries produce byte-identical `youtube.txt` and `ready.json` for the examples.
- [ ] Choose a license with the owner (none yet).
- [ ] `CHANGELOG.md`; tag `v1.0.0`.

## 5. Adoption (in the other repositories, one PR each)

- [ ] myvideo-uploader: read sealed v1 folders; keep legacy folders with a warning.
- [ ] AIVideoStudio: `metadata.json`, separate vertical folder, captions, thumbnail, seal.
- [ ] Farbound: packaging, `metadata.json`, `source/setup.json`, `video.mp4`, seal.
- [ ] procedural-ambient-audio-engine: Node package, structured chapters, `source/`, seal.

## Later (not v1)

- [ ] LLM-assisted metadata and SEO module (title/description/tags suggestions within the
  limits; never overwrite without the producer's choice).
- [ ] Thumbnail tools (frame scoring like Farbound's, text overlay, size checks).
- [ ] Queue file: which sealed folders to upload, when, to which channel.
