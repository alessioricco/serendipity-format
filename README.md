# serendipity-format

The shared standard for video upload folders produced by the serendipity.here apps
(AIVideoStudio, Farbound, procedural-ambient-audio-engine) and read by
[myvideo-uploader](https://github.com/alessioricco/myvideo-uploader).

It defines one folder layout and one `metadata.json` format, published as:

- a JSON Schema (`schema/`), the single source of truth;
- a dependency-free Python package (`python/`);
- a dependency-free Node/TypeScript package (repository root).

Status: draft, not yet released. See `docs/SPEC.md`.
