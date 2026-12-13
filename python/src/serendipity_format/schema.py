"""A small JSON Schema (Draft 2020-12) checker for the format's own schemas.

The package ships copies of `schema/*.schema.json` (a test keeps them identical) and checks
them here, without dependencies. Only the keywords those schemas use are supported; any
other keyword raises an error when the schema is loaded, so a schema change cannot be
silently ignored.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from importlib import resources
from typing import Any

_ANNOTATIONS = {"$schema", "$id", "title", "description", "$defs"}
_KEYWORDS = _ANNOTATIONS | {
    "$ref", "type", "const", "enum",
    "minLength", "maxLength", "pattern",
    "minimum", "exclusiveMinimum",
    "minItems", "items",
    "required", "properties", "patternProperties", "additionalProperties",
}


# ECMA-262 classes, which JSON Schema patterns use; Python's differ for some characters.
_ECMA_CLASSES = {
    "d": "0-9",
    "s": "\t\n\x0b\x0c\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff",
}


def translate(pattern: str) -> str:
    """Rewrite `\\d` and `\\s` to their ECMA-262 meaning, inside or outside a [...] class."""
    out = []
    in_class = False
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == "\\" and i + 1 < len(pattern):
            escaped = pattern[i + 1]
            if escaped in _ECMA_CLASSES:
                members = _ECMA_CLASSES[escaped]
                out.append(members if in_class else f"[{members}]")
            else:
                out.append(pattern[i:i + 2])
            i += 2
            continue
        if char == "[" and not in_class:
            in_class = True
        elif char == "]" and in_class:
            in_class = False
        out.append(char)
        i += 1
    return "".join(out)


@lru_cache(maxsize=None)
def _regex(pattern: str) -> re.Pattern[str]:
    return re.compile(translate(pattern))


def _is_number(value: Any) -> bool:
    # Python parses 1e400 as inf; Node parses it as Infinity, which is not a JSON number.
    if isinstance(value, float):
        return math.isfinite(value)
    return isinstance(value, int) and not isinstance(value, bool)


def _is_type(value: Any, kind: str) -> bool:
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "null":
        return value is None
    if kind == "number":
        return _is_number(value)
    if kind == "integer":
        # JSON Schema counts 5.0 as an integer, and Node cannot tell 5.0 from 5.
        return _is_number(value) and float(value).is_integer()
    raise ValueError(f"unsupported type {kind!r}")


def json_equal(a: Any, b: Any) -> bool:
    """Equality as JSON Schema defines it: `true` is not `1`, `1.0` is `1`."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_number(a) or _is_number(b):
        return _is_number(a) and _is_number(b) and a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(json_equal(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def _pointer(path: str, key: str | int) -> str:
    return f"{path}/{str(key).replace('~', '~0').replace('/', '~1')}"


class Schema:
    """A loaded schema. `errors(value)` returns one message per failed rule."""

    def __init__(self, document: dict[str, Any]):
        self.document = document
        self._check_keywords(document)

    def _check_keywords(self, schema: Any) -> None:
        if isinstance(schema, bool):
            return
        unknown = set(schema) - _KEYWORDS
        if unknown:
            raise ValueError(f"unsupported schema keywords: {sorted(unknown)}")
        for key in ("properties", "patternProperties", "$defs"):
            for sub in schema.get(key, {}).values():
                self._check_keywords(sub)
        for key in ("items", "additionalProperties"):
            if key in schema:
                self._check_keywords(schema[key])

    def _resolve(self, ref: str) -> Any:
        if not ref.startswith("#/"):
            raise ValueError(f"unsupported $ref {ref!r}")
        node: Any = self.document
        for part in ref[2:].split("/"):
            node = node[part.replace("~1", "/").replace("~0", "~")]
        return node

    def errors(self, value: Any) -> list[str]:
        out: list[str] = []
        self._validate(self.document, value, "", out)
        return out

    def _validate(self, schema: Any, value: Any, path: str, out: list[str]) -> None:
        where = path or "/"
        if schema is True:
            return
        if schema is False:
            out.append(f"{where}: not allowed")
            return
        if "$ref" in schema:
            self._validate(self._resolve(schema["$ref"]), value, path, out)
        kind = schema.get("type")
        if kind is not None and not _is_type(value, kind):
            out.append(f"{where}: must be of type {kind}")
            return
        if "const" in schema and not json_equal(value, schema["const"]):
            out.append(f"{where}: must be {json.dumps(schema['const'])}")
        if "enum" in schema and not any(json_equal(value, e) for e in schema["enum"]):
            options = ", ".join(json.dumps(e) for e in schema["enum"])
            out.append(f"{where}: must be one of {options}")

        if isinstance(value, str):
            if "minLength" in schema and len(value) < schema["minLength"]:
                out.append(f"{where}: shorter than {schema['minLength']} characters")
            if "maxLength" in schema and len(value) > schema["maxLength"]:
                out.append(f"{where}: longer than {schema['maxLength']} characters")
            if "pattern" in schema and not _regex(schema["pattern"]).search(value):
                out.append(f"{where}: does not match {schema['pattern']}")

        if _is_number(value):
            if "minimum" in schema and value < schema["minimum"]:
                out.append(f"{where}: must be at least {schema['minimum']}")
            if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
                out.append(f"{where}: must be greater than {schema['exclusiveMinimum']}")

        if isinstance(value, list):
            if "minItems" in schema and len(value) < schema["minItems"]:
                out.append(f"{where}: must have at least {schema['minItems']} items")
            if "items" in schema:
                for index, item in enumerate(value):
                    self._validate(schema["items"], item, _pointer(path, index), out)

        if isinstance(value, dict):
            for key in schema.get("required", []):
                if key not in value:
                    out.append(f"{where}: missing required key {key!r}")
            properties = schema.get("properties", {})
            patterns = schema.get("patternProperties", {})
            for key, item in value.items():
                matched = False
                if key in properties:
                    matched = True
                    self._validate(properties[key], item, _pointer(path, key), out)
                for pattern, sub in patterns.items():
                    if _regex(pattern).search(key):
                        matched = True
                        self._validate(sub, item, _pointer(path, key), out)
                if not matched and "additionalProperties" in schema:
                    extra = schema["additionalProperties"]
                    if extra is False:
                        out.append(f"{where}: unknown key {key!r}")
                    else:
                        self._validate(extra, item, _pointer(path, key), out)


@lru_cache(maxsize=None)
def load(name: str) -> Schema:
    """Load a bundled schema: "metadata" or "ready"."""
    text = resources.files(__package__).joinpath("schemas", f"{name}.schema.json").read_text("utf-8")
    return Schema(json.loads(text))
