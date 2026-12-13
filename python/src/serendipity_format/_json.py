"""JSON reading and writing that behaves the same as the Node library."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _reject_constant(name: str) -> Any:
    # Python accepts NaN and Infinity; JSON (and JSON.parse in Node) does not.
    raise ValueError(f"{name} is not valid JSON")


def loads(data: bytes) -> Any:
    """Parse strict UTF-8 JSON. Raises ValueError (including on a BOM or NaN)."""
    text = data.decode("utf-8")  # UnicodeDecodeError is a ValueError
    return json.loads(text, parse_constant=_reject_constant)


def dumps(value: Any) -> str:
    """Serialize like JSON.stringify(value, null, 2) plus a final newline."""
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write UTF-8 text with `\\n` line ends, replacing `path` in one step.

    The temporary file is hidden, so consumers ignore it if the write is interrupted.
    """
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)
