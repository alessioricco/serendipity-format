# Handover

State on 2026-12-31: v1.1.0 is released (adds `channel.md`), the apps use v1.0.0; the
marketing tool improves descriptions and suggests titles and tags.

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
- `made_for_kids` and `contains_synthetic_media` are settings of each producer app, passed
  explicitly when it builds metadata; no defaults in the libraries. No app is made for kids;
  only AIVideoStudio is AI-generated. See `PRODUCERS.md`.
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
- A sealed folder may be changed afterwards if it is checked and sealed again (SPEC 5.1;
  owner, 2026-12-28). Producers keep sealing as their last step, and the uploader keeps
  refusing a changed folder that was not sealed again.
- A release that the apps must take up opens one update task for each affected app
  (owner, 2026-12-28). The changelog says which apps; see "Releases" in `CLAUDE.md`.

- `channel.md` chooses the channel and playlist of a folder tree (SPEC 7; owner, 2026-12-31).
  Line by line, except that naming another channel drops the inherited playlist. It is not
  allowed inside a content folder: `playlist_id` already covers one video.

## Done

v1.0.0 is released (tag `v1.0.0` on `main`). Everything landed through pull requests:

- PR #1: `docs/SPEC.md`, `schema/*.schema.json`, 26 example folders (5 valid, 21
  invalid), `scripts/make_examples.py`, `scripts/check_schema.py`, these docs.
- PR #2: the Python package in `python/`. See "Python package" below.
- PR #3: the Node package at the repository root, and the Python/Node parity test. See
  "Node package" below.
- PR #4: CI and the Apache-2.0 license (chosen by the owner). See "CI" below.
- PR #5: release v1.0.0: `CHANGELOG.md`, versions `1.0.0`, SPEC wording of `youtube.txt`.
- PR #6: `PRODUCERS.md` brought up to date; audience and AI disclosure settled.

Adoption:

- myvideo-uploader reads v1 folders (its PR #9, pinned to `v1.0.0`). It validates with the
  Python library, skips unsealed folders without failing the run, checks the seal again
  right before upload, and takes metadata from `metadata.json` only, with
  `made_for_kids` and `contains_synthetic_media` as written. Legacy folders still work,
  with a deprecation warning. Captions are not uploaded yet: they wait for the YouTube API
  audit.
- procedural-ambient-audio-engine delivers v1 folders (merged to its `main`, pinned to
  `v1.0.0`). The CLI writes `metadata.json` and `youtube.txt` with the Node library, with
  chapters and `made_for_kids` / `contains_synthetic_media` both false from its publishing
  settings. The render server never seals; `rec.sh` seals each folder on the Mac after
  copying it, and leaves a folder that fails unsealed.
- Farbound delivers v1 folders (merged to its `main`). The library is vendored in
  `tools/vendor/serendipity_format` (copied from `v1.0.0`, with an update script), so the
  scripts stay stdlib-only; they check for Python 3.11+. `tools/youtube/settings.json`
  holds `made_for_kids` and `contains_synthetic_media` (both false) and category `alien`.
  Takes, nightly videos and Shorts are sealed once their texts are complete; otherwise
  they stay unsealed with `source/NOTE.txt`. The 11 older folders were converted.
- AIVideoStudio delivers v1 folders (its PR #1, pinned to `v1.0.0`): a `video` folder
  with a thumbnail frame and `captions/<lang>.vtt`, and a separate `short` folder. They are
  sealed on the Mac by `pull_videos.sh` after the copy is verified. Its first export (a
  video and its Short, 2026-12-21) passed the check.

## Not done yet

Adoption is complete: all four apps use format v1. The marketing layer (`MARKETING.md`)
improves descriptions and suggests titles and tags; what is left is in `TODO.md` under
"Later". The tool works with a real AI server, and the owner used `improve` on a real video
folder (2026-12-31); suggested titles were tried on it too. The model can still add a
small claim of its own, so the text must be read before sealing.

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

`invalid_channel_file` (a bad `channel.md`, SPEC 7) is not about a content folder, so
`validate` never reports it. Its cases are in `examples/channel-cases.json`, written by hand:
both libraries must give exactly the listed result, or the listed paths and messages.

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

## Node package

- Reads the schemas straight from `schema/` (npm installs the whole package from git), so
  there is no copy to keep in sync. Same small schema checker as Python, same rule.
- Synchronous API like Python's. SHA-256 is computed in 1 MiB chunks, so large videos are
  not loaded into memory.
- `writeMetadata` round-trips the object through JSON first, so `undefined` optional
  fields are dropped instead of failing the schema.
- Tests are plain `.mjs` files run against the built `dist/`, the code that ships.

### Parity between the libraries

`test/parity.test.mjs` sends 63 metadata cases and a list of numbers to `test/parity.py`
and requires identical issue codes and paths, canonical `metadata.json`, final description,
`youtube.txt` and number formatting. Both libraries also reproduce the examples' `ready.json`
and `youtube.txt` byte for byte. Traps already handled, to keep in mind when changing code:

- Lengths count Unicode code points (`[...s]`), not UTF-16 units (`s.length`).
- Schema patterns follow ECMA-262: Python rewrites `\d` to `[0-9]` and `\s` to the
  ECMA-262 whitespace set (Python's `\s` adds `\x1c`-`\x1f`, lacks `\ufeff`).
- `5.0` is an integer and equals `1`; `true` is not `1`; `1e400` (infinity) is not a
  number.
- JSON input: invalid UTF-8, a BOM, `NaN` and `Infinity` are `invalid_json`.
- JSON output: Python has its own serializer that writes exactly what
  `JSON.stringify(v, null, 2) + "\n"` writes, including number layout (`1e-7`, not
  `1e-07`) and escaped lone surrogates. `metadata.json` is always canonical: keys in SPEC
  section 2 order, then `x-` keys. `ready.json` files are sorted by path.

## Marketing tool

`marketing/` is its own Python package, `serendipity-marketing`, with its own version. The
libraries never import it. Choices to keep in mind when changing it:

- The AI is asked before the folder is touched, so a failure leaves a sealed folder sealed.
- A folder with errors is refused: sealing it again would hide damage that was there before.
- Links, hashtags and numbers are compared with the original. Other facts are left to the
  person who reads the text before sealing.
- Titles are checked by a second request in a new conversation, so that the model does not
  defend its own text. A review that misses a title is asked again, never taken as a pass.
- Pillow is optional and imported only by `draw.py`; the other commands work without it. New
  thumbnails are always drawn on the original picture, never on words already drawn.
- Suggestions are saved, so `apply` uses the exact text the person read. They carry the
  folder's `created_at`, and are refused after a new export of the video.
- Originals and our own last result are kept per field. That is how asking again starts from
  the original, while a text edited by hand counts as a new original.
- Redirects are refused, because `urllib` would send the API key to the new address.

## CI

`.github/workflows/ci.yml`, three jobs, actions pinned by commit SHA (update the SHA and the
version comment together):

- Schemas and examples: `make_examples.py` must leave `examples/` unchanged (so the
  generator and the committed folders cannot drift), then `check_schema.py`.
- Python 3.11 and latest `3.x`: installs `./python`, then `./marketing`, and tests the
  installed copies.
- Node 18, 22 and current: `npm ci` (which builds through `prepare`), then `npm test` with
  `REQUIRE_PARITY=1`, so a missing Python fails the parity test instead of skipping it.

`main` is protected by a repository ruleset named `main` (Settings, Rules, Rulesets): no
deletion or force push, changes only through pull requests merged with a merge commit, no
bypass, and the six checks above must pass. Their names are the job names: `Schemas and
examples`, `Python 3.11`, `Python 3.x`, `Node 18`, `Node 22`, `Node current`. When a job
is renamed or the matrix changes, update the ruleset's required checks in the same change,
or pull requests stay blocked waiting for a check that never runs.

## Context worth knowing

- The YouTube project of the uploader is under a YouTube API Services audit (submitted
  2026-12-13). Until it passes, API uploads are locked private, so there is no rush to
  migrate producers before the library is solid.
- Producers render on a GPU server and copy to the Mac with rsync or `ssh tail` + `.part`
  files; sealing belongs at the end of that copy, on the Mac.
