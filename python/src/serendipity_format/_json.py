"""JSON reading and writing that behaves the same as the Node library."""

from __future__ import annotations

import json
import math
import os
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def _reject_constant(name: str) -> Any:
    # Python accepts NaN and Infinity; JSON (and JSON.parse in Node) does not.
    raise ValueError(f"{name} is not valid JSON")


def loads(data: bytes) -> Any:
    """Parse strict UTF-8 JSON. Raises ValueError (including on a BOM or NaN)."""
    text = data.decode("utf-8")  # UnicodeDecodeError is a ValueError
    return json.loads(text, parse_constant=_reject_constant)


def js_number(value: float) -> str:
    """Format a float as JavaScript's Number.prototype.toString does.

    Both languages pick the same shortest round-trip digits; only the layout differs
    (Python writes 1e-07 and 1e+16, JavaScript 1e-7 and 10000000000000000).
    """
    if not math.isfinite(value):
        return "null"  # what JSON.stringify writes
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    _, digits_tuple, exponent = Decimal(repr(abs(value))).as_tuple()
    digits = "".join(map(str, digits_tuple)).rstrip("0")
    exponent += len("".join(map(str, digits_tuple))) - len(digits)
    k = len(digits)
    n = k + exponent  # value = 0.digits * 10**n
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * -n + digits
    mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
    return f"{sign}{mantissa}e{'+' if n - 1 >= 0 else '-'}{abs(n - 1)}"


def _string(value: str) -> str:
    text = json.dumps(value, ensure_ascii=False)
    # JSON.stringify escapes lone surrogates; Python would write them raw.
    return _LONE_SURROGATE.sub(lambda m: f"\\u{ord(m.group()):04x}", text)


def _encode(value: Any, indent: str) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return js_number(value)
    if isinstance(value, str):
        return _string(value)
    inner = indent + "  "
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        items = ",\n".join(inner + _encode(v, inner) for v in value)
        return f"[\n{items}\n{indent}]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = ",\n".join(f"{inner}{_string(str(k))}: {_encode(v, inner)}" for k, v in value.items())
        return f"{{\n{items}\n{indent}}}"
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def dumps(value: Any) -> str:
    """Serialize exactly like JSON.stringify(value, null, 2), plus a final newline."""
    return _encode(value, "") + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write UTF-8 text with `\\n` line ends, replacing `path` in one step.

    The temporary file is hidden, so consumers ignore it if the write is interrupted.
    """
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)
