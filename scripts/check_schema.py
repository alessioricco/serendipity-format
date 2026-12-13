"""Check the JSON Schemas against the example folders.

Dev-only: needs `jsonschema` (pip install jsonschema). The libraries themselves stay
dependency-free. Run from the repository root:  python3 scripts/check_schema.py

Valid examples must pass both schemas. Invalid examples whose expected error is
`metadata_schema` or `unsupported_format_version` must fail metadata.schema.json; every other
invalid example breaks a rule the schema cannot express (checksums, file layout, tag total,
chapter spacing) and must pass the schemas, because only the libraries can catch it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parent.parent
SCHEMA_ERRORS = {"metadata_schema", "unsupported_format_version"}


def load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    metadata = Draft202012Validator(load(REPO / "schema" / "metadata.schema.json"))
    ready = Draft202012Validator(load(REPO / "schema" / "ready.schema.json"))
    Draft202012Validator.check_schema(metadata.schema)
    Draft202012Validator.check_schema(ready.schema)

    failures = 0
    for folder in sorted((REPO / "examples").glob("*/*")):
        expected_file = folder / "expected-error.txt"
        expected = expected_file.read_text().strip() if expected_file.exists() else "valid"
        meta_errors = [e.message for e in metadata.iter_errors(load(folder / "metadata.json"))]
        ready_errors = []
        if (folder / "ready.json").exists():
            ready_errors = [e.message for e in ready.iter_errors(load(folder / "ready.json"))]
        ok = bool(meta_errors) == (expected in SCHEMA_ERRORS) and not ready_errors
        failures += not ok
        status = "ok " if ok else "BAD"
        detail = (meta_errors + ready_errors)[:1]
        print(f"{status} {folder.parent.name}/{folder.name}  expected={expected}  {detail}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
