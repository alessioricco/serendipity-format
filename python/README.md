# serendipity-format (Python)

Read, write and validate serendipity-format content folders. The format is defined in
[`docs/SPEC.md`](../docs/SPEC.md). Python 3.11+, no runtime dependencies.

## Install

Pin a tag:

```bash
pip install "serendipity-format @ git+https://github.com/alessioricco/serendipity-format@vX.Y.Z#subdirectory=python"
```

## Producers

```python
from serendipity_format import Chapter, Metadata, Producer, now, seal, write_metadata

write_metadata(folder, Metadata(
    kind="video",
    producer=Producer(name="farbound", version="2026.12.13"),
    created_at=now(),
    duration_seconds=600,
    title="A quiet planet at dusk",
    description="Ten minutes of slow ambient music.",
    tags=["ambient", "sleep music"],
    chapters=[Chapter(start_seconds=0, title="Dusk"),
              Chapter(start_seconds=120, title="Night"),
              Chapter(start_seconds=300, title="Dawn")],
    language="en",
    made_for_kids=False,
    contains_synthetic_media=True,
))
# ... write video.mp4, thumbnail.jpg, captions/, source/ ...
seal(folder)  # last, on the machine that uploads
```

`write_metadata` writes `metadata.json` and `youtube.txt`, and removes `ready.json` if the
folder was sealed. It raises `FormatError` (with `.issues`) and writes nothing if the
metadata breaks a rule. `seal` raises `FormatError` if the folder is not valid.

## Consumers

```python
from serendipity_format import Metadata, errors, final_description, validate

issues = validate(folder)            # checksums=False to check sizes only
if errors(issues):
    ...                              # do not upload; each issue has .code, .path, .message
metadata = Metadata.from_json((folder / "metadata.json").read_bytes())
description = final_description(metadata)   # description plus chapter lines
```

`verify(folder)` runs only the `ready.json` checks. Issue codes are listed in
[`docs/HANDOVER.md`](../docs/HANDOVER.md).

## Channel and playlist of a folder tree

A `channel.md` above the video folders says where they go (SPEC section 7).

```python
from serendipity_format import resolve_channel, write_channel_file

write_channel_file(root / "lounge", channel="@SomeHandle", playlist="PL... or a link")
target = resolve_channel(folder, root)   # root: always the same folder, not the one you upload
target.channel, target.playlist_id       # None: no file says, use your default
target.channel_file                      # which file decided, for messages
```

Both raise `FormatError` (`invalid_channel_file`) on a bad line. `read_channel_file(folder)`
reads one file.

## Command line

```bash
python -m serendipity_format validate PATH...   # exit 1 if any folder has errors
python -m serendipity_format seal PATH...
```

The same commands are installed as `serendipity-format`.

## Development

```bash
cd python
PYTHONPATH=src python3 -m unittest discover -s tests
```

The schemas in `src/serendipity_format/schemas/` are copies of `../schema/`; a test fails
if they differ. Copy them after changing a schema:
`cp schema/*.schema.json python/src/serendipity_format/schemas/`.
