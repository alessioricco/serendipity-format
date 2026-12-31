"""Read, write and validate serendipity-format content folders (docs/SPEC.md).

Producers:  write_metadata(folder, Metadata(...)), then seal(folder) as the last step.
Consumers:  validate(folder); upload only if errors(issues) is empty.
"""

from .channel import (
    ChannelFile,
    ChannelTarget,
    read_channel_file,
    resolve_channel,
    write_channel_file,
)
from .folder import seal, sealable_files, validate, verify, write_metadata
from .issues import FormatError, Issue, errors, warnings
from .metadata import (
    FORMAT_VERSION,
    Chapter,
    Metadata,
    Producer,
    Social,
    final_description,
    now,
    tags_length,
    youtube_txt,
)

__version__ = "1.1.0"

__all__ = [
    "FORMAT_VERSION",
    "ChannelFile",
    "ChannelTarget",
    "Chapter",
    "FormatError",
    "Issue",
    "Metadata",
    "Producer",
    "Social",
    "errors",
    "final_description",
    "now",
    "read_channel_file",
    "resolve_channel",
    "seal",
    "sealable_files",
    "tags_length",
    "validate",
    "verify",
    "warnings",
    "write_channel_file",
    "write_metadata",
    "youtube_txt",
]
