# serendipity-format

The shared standard for video upload folders produced by the serendipity.here apps
(AIVideoStudio, Farbound, procedural-ambient-audio-engine) and read by
[myvideo-uploader](https://github.com/alessioricco/myvideo-uploader).

It defines one folder layout and one `metadata.json` format, published as:

- a JSON Schema (`schema/`), the single source of truth;
- a dependency-free Python package (`python/`);
- a dependency-free Node/TypeScript package (repository root).

Status: v1.1.0 released; see `CHANGELOG.md`. Start with `docs/SPEC.md`; contributors and Claude Code
sessions start with `CLAUDE.md` and `docs/HANDOVER.md`.

## Node

Node 18+, ESM, no runtime dependencies. Pin a tag:

```bash
npm install github:alessioricco/serendipity-format#vX.Y.Z
```

```js
import { errors, now, seal, validate, writeMetadata } from "serendipity-format";

// Producer: write the metadata, then seal last, on the machine that uploads.
writeMetadata(folder, {
  format_version: 1, kind: "video", producer: { name: "procedural-ambient-audio-engine" },
  created_at: now(), duration_seconds: 600, title: "A quiet planet at dusk",
  description: "Ten minutes of slow ambient music.", tags: ["ambient"],
  chapters: [{ start_seconds: 0, title: "Dusk" }, { start_seconds: 120, title: "Night" },
             { start_seconds: 300, title: "Dawn" }],
  language: "en", made_for_kids: false, contains_synthetic_media: true,
});
seal(folder);

// Consumer: upload only if there are no errors.
const issues = validate(folder);       // { checksums: false } checks sizes only
if (errors(issues).length) { /* each issue has code, path, message */ }
```

The API matches the Python package (`validate`, `verify`, `seal`, `writeMetadata`,
`parseMetadata`, `finalDescription`, `youtubeTxt`, and `readChannelFile`, `resolveChannel`,
`writeChannelFile` for `channel.md`), with the same issue codes. Command line:
`npx serendipity-format validate|seal PATH...`.

## Python

See [`python/README.md`](python/README.md).

## Marketing tool

`marketing/` holds a separate Python package that improves a folder's description with an
AI model. The libraries don't depend on it. See [`marketing/README.md`](marketing/README.md).

## License

Apache-2.0, see [`LICENSE`](LICENSE).

## Development

```bash
npm install && npm test                                   # Node, plus the Python parity test
(cd python && PYTHONPATH=src python3 -m unittest discover -s tests)
PYTHONPATH=python/src:marketing/src python3 -m unittest discover -s marketing/tests
```
