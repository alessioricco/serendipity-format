# Handover

State on 2026-12-13, written at the end of the session that created this repository.

## Why this exists

Three apps produce videos for the serendipity.here YouTube channels, and each wrote its own
folder layout and metadata format (see `PRODUCERS.md`). The uploader (myvideo-uploader)
coped with loose rules, but it could not rely on any field, could not tell a finished folder
from one still being copied, and could not support chapters, captions or Shorts cleanly. The
owner decided to define one standard in a shared library that all four projects depend on,
and to extend that library later with LLM-assisted metadata and SEO, thumbnail tools and a
queue file.

## Decisions taken (with the owner)

- Separate public repository `serendipity-format`, not a part of the uploader: the format
  will outgrow the uploader, has its own release cycle, and must stay away from the
  uploader's OAuth credentials.
- Languages: Python and Node only. JSON Schema is the shared source of truth; two thin,
  dependency-free libraries implement it; shared example folders keep them identical.
- Distribution: installed from git, pinned to tags `vMAJOR.MINOR.PATCH`.
  - Python: `pip install "serendipity-format @ git+https://github.com/alessioricco/serendipity-format@vX.Y.Z#subdirectory=python"`.
  - Node: `npm install github:alessioricco/serendipity-format#vX.Y.Z` (npm cannot install a
    git subdirectory, so `package.json` lives at the repository root).
- `metadata.json` is the machine-readable source; `youtube.txt` is a generated copy for
  people and is never read by consumers.
- One folder per video; a vertical version or Short is its own folder with `kind: short`.
- Generator settings and other app files go under `source/`, which consumers ignore.
- `ready.json`, written last by the step that makes the folder final on the upload machine,
  lists every file with size and SHA-256. No `ready.json`, no upload.
- `duration_seconds` is required: chapter rules and `M:SS` vs `H:MM:SS` depend on it.
- Text limits follow YouTube and the uploader's existing checks: title 1-100, description
  5000 including chapter lines, no `<` or `>`, total tag length 500 counted the YouTube way.
- Thumbnail: exactly one for `kind: video`; zero or one for `kind: short` (YouTube's API
  cannot reliably set a custom thumbnail on a Short).
- No `publish_at` in `metadata.json`: scheduling is the uploader's run (`--publish-at`) or,
  later, the queue file. A sealed folder never changes to be rescheduled. It can return as
  an optional field later without breaking v1; removing it later would have broken v1.
- Captions have no kind in v1: each file is uploaded as a normal track for its language.
- `youtube.txt` differing from `metadata.json` is a warning (`youtube_txt_mismatch`), never
  an error: consumers don't read it.

## Done

- Repository created (public), `main` has only the README.
- Branch `spec/v1-draft` (pull request open) with:
  - `docs/SPEC.md` v1 draft,
  - `schema/metadata.schema.json`, `schema/ready.schema.json`,
  - 26 example folders (5 valid, 21 invalid with expected error codes),
  - `scripts/make_examples.py` and `scripts/check_schema.py`; all 26 examples behave as
    expected against the schemas (checked with `jsonschema`, Draft 2020-12),
  - this handover, `PRODUCERS.md`, `CLAUDE.md`, `TODO.md`.

- Spec merged to `main` (PR #1).
- Python package in `python/` (branch `python/package`): `validate`, `verify`, `seal`,
  `write_metadata`, the `Metadata` model, `final_description`, `youtube_txt`, a CLI, and 37
  stdlib `unittest` tests, passing on Python 3.11 and 3.14. See "Python package" below.

## Not done yet

See `TODO.md`. In short: write the Python package, then the Node package, add CI, tag v1.0.0, then migrate
the uploader and the three producers one at a time.

## Error codes used by the examples

Both libraries must report these codes (one per failure kind):

| Code | Meaning |
|---|---|
| `not_ready` | no `ready.json` |
| `unsupported_format_version` | `format_version` is not 1 |
| `metadata_schema` | `metadata.json` fails the JSON Schema (unknown key, missing key, bad type, `<`/`>`, fewer than 3 chapters) |
| `tags_too_long` | total tag length over 500 (YouTube counting) |
| `invalid_chapters` | not from 0, not increasing, shorter than 10 s, or past the end |
| `thumbnail_count` | more than one thumbnail, or none for `kind: video` |
| `missing_file` | a required or sealed file is missing |
| `unexpected_file` | a top-level file or folder that the format does not allow |
| `unlisted_file` | a file present but not listed in `ready.json` |
| `checksum_mismatch` | size or SHA-256 differs from `ready.json` |
| `invalid_json` | `metadata.json` or `ready.json` is not valid JSON |
| `ready_schema` | `ready.json` fails the JSON Schema |
| `description_too_long` | description over 5000 characters once chapter lines are added |
| `invalid_folder_name` | folder name does not match the pattern in SPEC section 1 |

Warnings (the folder stays valid) are named in `expected-warning.txt` of a valid example:

| Code | Meaning |
|---|---|
| `youtube_txt_mismatch` | `youtube.txt` differs from what the library generates |

## Python package

- Zero dependencies. The schemas are bundled as copies in
  `python/src/serendipity_format/schemas/` and checked by a small JSON Schema checker that
  supports only the keywords our schemas use; an unknown keyword is an error at load time.
  A test fails if the copies differ from `schema/`.
- `validate` reports everything it finds, deduplicated by (code, path). An unknown
  `format_version`, a schema failure or JSON that does not parse stops the checks of that
  file, so the examples report exactly one code.
- `write_metadata` validates first and removes `ready.json`: a changed folder is not complete
  until sealed again. `seal` refuses a folder with errors. Writes go through a hidden
  temporary file and a rename.
- Caption files with a bad name, a duplicate language (`en.vtt` + `en.srt`) or a
  subfolder in `captions/` are `unexpected_file`.
- The tests copy each example to a temporary folder of the same name without
  `expected-*.txt`, and check that the codes reported are exactly the expected ones. They
  also check that `seal` and `youtube_txt` reproduce the examples byte for byte.

### Parity traps for the Node library

The Python code already handles these; Node must match:

- Lengths count Unicode code points (`[...s].length`), not UTF-16 units (`s.length`).
- Schema `\d` is ASCII-only in both; Python needs a rewrite, Node does not. Schema `\s`
  (hashtags) differs slightly between the engines for rare characters; accept it.
- `5.0` is an integer and equals `1`-style constants; `true` is not `1`.
- JSON: reject a BOM, `NaN` and `Infinity` (Node's `JSON.parse` already does).
- Output: `JSON.stringify(v, null, 2) + "\n"`; whole floats in `duration_seconds` and
  `start_seconds` written as integers; `metadata.json` keys in SPEC section 2 order, then
  `x-` keys; `ready.json` files sorted by path.

## Context worth knowing

- The YouTube project of the uploader is under a YouTube API Services audit (submitted
  2026-12-13). Until it passes, API uploads are locked private, so there is no rush to
  migrate producers before the library is solid.
- Producers render on a GPU server and copy to the Mac with rsync or `ssh tail` + `.part`
  files; sealing belongs at the end of that copy, on the Mac.
- AIVideoStudio's chapters already follow YouTube's rules; the ambient engine writes chapter
  lines in its description and must switch to structured chapters.
