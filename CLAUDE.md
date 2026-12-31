# serendipity-format: instructions for Claude Code

Read this first, then `docs/HANDOVER.md` (where the work stands), `docs/SPEC.md` (the
standard) and `TODO.md` (what to do next).

## What this project is

A shared, versioned standard for the folders that the serendipity.here video apps produce
for YouTube upload, plus the libraries that read and write them. One folder = one video:
`video.mp4`, `thumbnail.{jpg,jpeg,png}`, `metadata.json`, `youtube.txt`, optional
`captions/` and `source/`, and `ready.json` written last.

Users of this project:

- Producers: AIVideoStudio (Python 3.12, uv), Farbound (Bash + stdlib-only Python 3
  scripts, with a vendored copy of the Python package), procedural-ambient-audio-engine (TypeScript, ESM, Node 22).
- Consumer: myvideo-uploader (Python 3.11+, typer, pydantic), the uploader CLI.

Each of them is a separate git repository next to this one and installs this project from
git, pinned to a tag.

## Non-negotiable rules

1. `schema/*.schema.json` and `docs/SPEC.md` are the source of truth. Change them first,
   then the libraries, then the examples. The JSON Schema covers JSON shape; rules it cannot
   express (total tag length, chapter spacing, file layout, checksums) live in SPEC.md and
   in both libraries.
2. The Python and Node libraries must behave identically. Both are tested against the same
   folders in `examples/`; every invalid example names the expected error code in
   `expected-error.txt`, and both libraries must report exactly that code.
3. Zero runtime dependencies in both libraries (Farbound runs stdlib-only Python; producers
   run on a render server in Docker). Dev/test dependencies are fine.
4. Never break `format_version: 1`. Optional additions are minor library releases;
   anything incompatible is a new `format_version` with a migration note.
5. Consumers must never read `youtube.txt` or anything under `source/`. `metadata.json` is
   the only metadata source.
6. A folder without a valid `ready.json` is not finished and must never be uploaded.
7. This repository is public. Never commit credentials, OAuth tokens, channel IDs, playlist
   IDs, real video content, personal data, local absolute paths or host names. Examples use
   placeholder bytes.
8. The libraries never upload or contact YouTube. That is the uploader's job. Anything that
   talks to another service, such as an AI model, goes in `marketing/`, never in a library.

## Layout

```
docs/SPEC.md                 the standard (normative)
docs/HANDOVER.md             state of the work, decisions, context
docs/PRODUCERS.md            what each app writes today, and how it migrates
docs/MARKETING.md            design note: SEO and thumbnail tools (built in marketing/)
schema/metadata.schema.json  JSON Schema for metadata.json
schema/ready.schema.json     JSON Schema for ready.json
examples/valid/*             folders that must validate
examples/invalid/*           folders that must fail with expected-error.txt
examples/channel-cases.json  channel.md cases that both libraries must pass (SPEC 7)
scripts/make_examples.py     regenerates examples/ (stdlib only)
scripts/check_schema.py      checks the schemas against examples (needs jsonschema)
python/                      Python package (bundles copies of schema/*.json)
marketing/                   separate Python package: improves texts with an AI model
package.json + src/          Node/TypeScript package (reads schema/ directly)
test/                        Node tests, including the Python/Node parity test
```

## Commands

```bash
python3 scripts/make_examples.py      # regenerate examples after changing the generator
python3 -m venv .venv && .venv/bin/pip install jsonschema
.venv/bin/python scripts/check_schema.py
cp schema/*.schema.json python/src/serendipity_format/schemas/   # after a schema change
(cd python && PYTHONPATH=src python3 -m unittest discover -s tests)
PYTHONPATH=python/src:marketing/src python3 -m unittest discover -s marketing/tests
npm install && npm test                # builds dist/, runs Node tests and the parity test
```

## Working conventions

- Branch per change, pull request to `main`, merge commits. Don't push to `main` directly
  unless the owner asks.
- Keep docs in plain, short sentences. Update `docs/HANDOVER.md` and `TODO.md` when a
  milestone lands.
- Release: tag `vMAJOR.MINOR.PATCH` on `main`; producers pin tags. See "Releases".

## Releases

The apps pin a tag, so a release changes nothing for them until they move the pin. Tell
them only when they need to.

1. Every `CHANGELOG.md` entry ends with an "Action for the apps" line: which apps must
   update and why, or "none".
   - Documents only: no release.
   - Patch (`1.0.x`), a library bug fix: every app that uses the affected library.
   - Minor (`1.x.0`), a new optional field or function: the apps that will use it, and the
     uploader whenever it must read something new.
   - New `format_version`: every app, with the migration note.
2. Tag the release on `main` and publish the GitHub release.
3. Open one update task for each app named in that line, in that app's own task list:
   the new tag, why, and what to check. The uploader goes first when the change touches
   what it reads. Farbound vendors the library: its task is to run its update script, not
   to move a pin.
