"""Validation issues and their codes.

The codes are part of the format: the Python and Node libraries report the same code for
the same failure (see docs/HANDOVER.md and examples/).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# Errors: the folder must not be uploaded.
NOT_READY = "not_ready"
UNSUPPORTED_FORMAT_VERSION = "unsupported_format_version"
INVALID_JSON = "invalid_json"
METADATA_SCHEMA = "metadata_schema"
READY_SCHEMA = "ready_schema"
TAGS_TOO_LONG = "tags_too_long"
DESCRIPTION_TOO_LONG = "description_too_long"
INVALID_CHAPTERS = "invalid_chapters"
INVALID_FOLDER_NAME = "invalid_folder_name"
THUMBNAIL_COUNT = "thumbnail_count"
MISSING_FILE = "missing_file"
UNEXPECTED_FILE = "unexpected_file"
UNLISTED_FILE = "unlisted_file"
CHECKSUM_MISMATCH = "checksum_mismatch"
# Not about a content folder: a channel.md in a folder above it (SPEC section 7).
INVALID_CHANNEL_FILE = "invalid_channel_file"

# Warnings: the folder stays valid.
YOUTUBE_TXT_MISMATCH = "youtube_txt_mismatch"

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Issue:
    """One problem found in a folder.

    `path` is the file the issue is about, relative to the folder with `/` separators, or
    None when it is about the folder as a whole.
    """

    code: str
    message: str
    path: str | None = None
    severity: Severity = "error"

    def __str__(self) -> str:
        where = f"{self.path}: " if self.path else ""
        return f"{self.severity} {self.code}: {where}{self.message}"


def errors(issues: list[Issue]) -> list[Issue]:
    """The issues that make a folder invalid."""
    return [i for i in issues if i.severity == "error"]


def warnings(issues: list[Issue]) -> list[Issue]:
    """The issues that leave a folder valid."""
    return [i for i in issues if i.severity == "warning"]


class FormatError(ValueError):
    """Raised when data or a folder breaks the format; `issues` says how."""

    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(str(i) for i in issues) or "invalid")
