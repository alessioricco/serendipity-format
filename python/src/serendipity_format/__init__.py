"""Read, write and validate serendipity-format content folders (docs/SPEC.md).

Producers:  write_metadata(folder, Metadata(...)), then seal(folder) as the last step.
Consumers:  validate(folder); upload only if errors(issues) is empty.
"""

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

__version__ = "1.0.0.dev0"

__all__ = [
    "FORMAT_VERSION",
    "Chapter",
    "FormatError",
    "Issue",
    "Metadata",
    "Producer",
    "Social",
    "errors",
    "final_description",
    "now",
    "seal",
    "sealable_files",
    "tags_length",
    "validate",
    "verify",
    "warnings",
    "write_metadata",
    "youtube_txt",
]
