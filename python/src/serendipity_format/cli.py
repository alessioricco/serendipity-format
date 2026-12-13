"""Command line: `python -m serendipity_format validate|seal PATH...`.

Exit status: 0 when every folder is valid (warnings allowed), 1 when any has errors,
2 on a usage error such as a path that is not a folder.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .folder import seal, validate
from .issues import FormatError, errors


def _validate(paths: list[str], checksums: bool) -> int:
    status = 0
    for path in paths:
        issues = validate(path, checksums=checksums)
        for issue in issues:
            print(f"{path}: {issue}")
        if errors(issues):
            status = 1
        else:
            print(f"{path}: valid")
    return status


def _seal(paths: list[str]) -> int:
    status = 0
    for path in paths:
        try:
            ready = seal(path)
        except FormatError as exc:
            for issue in exc.issues:
                print(f"{path}: {issue}")
            print(f"{path}: not sealed")
            status = 1
        else:
            print(f"{path}: sealed {len(ready['files'])} files")
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="serendipity-format", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("validate", help="check content folders")
    check.add_argument("paths", nargs="+", metavar="PATH")
    check.add_argument("--no-checksums", action="store_true", help="check sizes only, skip SHA-256")
    write = commands.add_parser("seal", help="write ready.json in content folders")
    write.add_argument("paths", nargs="+", metavar="PATH")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _validate(args.paths, checksums=not args.no_checksums)
        return _seal(args.paths)
    except (NotADirectoryError, ValueError) as exc:
        print(f"serendipity-format: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
