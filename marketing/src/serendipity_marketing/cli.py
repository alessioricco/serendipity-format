"""Command line: `serendipity-marketing improve|restore FOLDER...`.

Exit status: 0 when every folder was handled, 1 when any failed (it is left as it was),
2 on a usage or settings error.
"""

from __future__ import annotations

import argparse
import shlex
import sys
from functools import partial

from serendipity_format import FormatError

from . import __version__
from .ai import DEFAULT_TIMEOUT, AIError, SettingsError, chat, load_settings
from .improve import ImproveError, Result, improve, restore


def _report(path: str, result: Result, dry_run: bool) -> None:
    if dry_run:
        print(f"{path}: suggestion only, nothing changed\n\n{result.after}\n")
    elif not result.changed:
        print(f"{path}: the description is already that text, nothing changed")
    else:
        print(f"{path}: description changed\n\n{result.after}\n")
        print("Read youtube.txt in the folder, then seal it: it cannot be uploaded before that.")
        print(f"  python -m serendipity_format seal {shlex.quote(path)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="serendipity-marketing", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    better = commands.add_parser("improve", help="rewrite the description with an AI model")
    better.add_argument("paths", nargs="+", metavar="FOLDER")
    better.add_argument("--dry-run", action="store_true", help="print the suggestion, change nothing")
    better.add_argument("--env-file", metavar="FILE", help="settings file (default: ./.env)")
    better.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SECONDS",
                        help="how long to wait for the AI server (default: %(default)g)")
    back = commands.add_parser("restore", help="put the original description back")
    back.add_argument("paths", nargs="+", metavar="FOLDER")
    args = parser.parse_args(argv)

    dry_run = args.command == "improve" and args.dry_run
    if args.command == "improve":
        try:
            settings = load_settings(args.env_file, timeout=args.timeout)
        except (SettingsError, OSError, UnicodeDecodeError) as exc:
            print(f"serendipity-marketing: {exc}", file=sys.stderr)
            return 2
        run = partial(improve, chat=partial(chat, settings), dry_run=dry_run)
    else:
        run = restore

    status = 0
    for path in args.paths:
        try:
            result = run(path)
        except (ImproveError, AIError, FormatError, OSError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            status = 1
        else:
            _report(path, result, dry_run)
    return status


if __name__ == "__main__":
    sys.exit(main())
