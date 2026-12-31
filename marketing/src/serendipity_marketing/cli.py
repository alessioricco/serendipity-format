"""Command line: `serendipity-marketing improve|suggest|thumbnails|apply|restore FOLDER`.

Exit status: 0 when every folder was handled, 1 when any failed (it is left as it was),
2 on a usage or settings error.
"""

from __future__ import annotations

import argparse
import shlex
import sys
from functools import partial
from typing import Callable

from serendipity_format import FormatError, Metadata

from . import __version__
from .ai import DEFAULT_TIMEOUT, AIError, SettingsError, chat, load_settings
from .folder import FIELDS, ImproveError, Result, restore
from .improve import improve
from .thumbnails import Phrase, make_thumbnails, restore_thumbnail, use_thumbnail
from .titles import Suggestions, apply, suggest


def _report_result(path: str, result: Result) -> None:
    if not result.changed:
        print(f"{path}: already so, nothing changed")
        return
    for field in FIELDS:
        value = getattr(result.after, field)
        if value != getattr(result.before, field):
            text = value if isinstance(value, str) else ", ".join(value)
            print(f"{path}: {field} changed\n\n{text}\n")
    _report_seal(path, "Read youtube.txt in the folder")


def _report_seal(path: str, first: str) -> None:
    print(f"{first}, then seal it: it cannot be uploaded before that.")
    print(f"  python -m serendipity_format seal {shlex.quote(path)}")


def _report_thumbnail(path: str, changed: bool) -> None:
    if not changed:
        print(f"{path}: already so, nothing changed")
        return
    print(f"{path}: thumbnail changed")
    _report_seal(path, "Look at the thumbnail in the folder")


def _report_thumbnails(path: str, made: list) -> None:
    print(f"{path}: {len(made)} thumbnails made, the folder's own has not changed\n")
    for number, (phrase, image) in enumerate(made, 1):
        print(f"  {number}. {phrase}\n     {image}")
    print("\nLook at them, then use one:")
    print(f"  serendipity-marketing apply {shlex.quote(path)} --thumbnail 1")


def _report_dry_run(path: str, result: Result) -> None:
    print(f"{path}: suggestion only, nothing changed\n\n{result.after.description}\n")


def _report_suggestions(path: str, found: tuple[Metadata, Suggestions]) -> None:
    metadata, new = found
    print(f"{path}: suggestions only, nothing changed\n\nTITLES\n  now: {metadata.title}")
    for number, title in enumerate(new.titles, 1):
        print(f"  {number}. {title}  ({len(title)} characters)")
    old_keys, new_keys = ({t.casefold() for t in tags} for tags in (metadata.tags, new.tags))
    added = [t for t in new.tags if t.casefold() not in old_keys]
    dropped = [t for t in metadata.tags if t.casefold() not in new_keys]
    print(f"\nTAGS\n  {', '.join(new.tags)}")
    print(f"  added: {', '.join(added) or 'none'}\n  dropped: {', '.join(dropped) or 'none'}\n")
    print("Use a title, the tags, or both:")
    print(f"  serendipity-marketing apply {shlex.quote(path)} --title 1 --tags")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="serendipity-marketing", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    better = commands.add_parser("improve", help="rewrite the description with an AI model")
    better.add_argument("--dry-run", action="store_true", help="print the suggestion, change nothing")
    ideas = commands.add_parser("suggest", help="suggest titles and tags; changes nothing")
    pictures = commands.add_parser("thumbnails", help="make three thumbnails with words; changes nothing")
    pictures.add_argument("--words", action="append", metavar="'MAIN / second line'",
                          help="your own words instead of the AI's; up to three times")
    pictures.add_argument("--at", type=float, metavar="SECONDS",
                          help="draw on this moment of the video, not on the folder's thumbnail")
    for command in (better, ideas, pictures):
        command.add_argument("paths", nargs="+", metavar="FOLDER")
        command.add_argument("--env-file", metavar="FILE", help="settings file (default: ./.env)")
        command.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SECONDS",
                             help="how long to wait for the AI server (default: %(default)g)")
    use = commands.add_parser("apply", help="use a suggested title, the suggested tags or a thumbnail")
    use.add_argument("paths", nargs=1, metavar="FOLDER")
    choice = use.add_mutually_exclusive_group()
    choice.add_argument("--title", type=int, metavar="N", help="the suggested title with this number")
    choice.add_argument("--own-title", metavar="TEXT", help="a title of your own")
    use.add_argument("--tags", action="store_true", help="the suggested tags")
    use.add_argument("--thumbnail", type=int, metavar="N", help="the thumbnail with this number, on its own")
    back = commands.add_parser("restore", help="put the original title, description and tags back")
    back.add_argument("paths", nargs="+", metavar="FOLDER")
    back.add_argument("--only", choices=(*FIELDS, "thumbnail"),
                      help="put back only this one; the thumbnail is put back only this way")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    run: Callable
    report: Callable = _report_result
    if args.command == "thumbnails" and args.words:
        words = [Phrase(*(part.strip() for part in text.split("/", 1))) for text in args.words]
        run, report = partial(make_thumbnails, words=words, at=args.at), _report_thumbnails
    elif args.command in ("improve", "suggest", "thumbnails"):
        try:
            talk = partial(chat, load_settings(args.env_file, timeout=args.timeout))
        except (SettingsError, OSError, UnicodeDecodeError) as exc:
            print(f"serendipity-marketing: {exc}", file=sys.stderr)
            return 2
        if args.command == "thumbnails":
            run, report = partial(make_thumbnails, chat=talk, at=args.at), _report_thumbnails
        elif args.command == "suggest":
            run, report = partial(suggest, chat=talk), _report_suggestions
        else:
            run = partial(improve, chat=talk, dry_run=args.dry_run)
            report = _report_dry_run if args.dry_run else _report_result
    elif args.command == "apply":
        title = args.title if args.title is not None else args.own_title
        texts = title is not None or args.tags
        if texts == (args.thumbnail is not None):
            parser.error("apply needs --title, --own-title or --tags; or --thumbnail on its own")
        if texts:
            run = partial(apply, title=title, tags=args.tags)
        else:
            run, report = partial(use_thumbnail, number=args.thumbnail), _report_thumbnail
    elif args.only == "thumbnail":
        run, report = restore_thumbnail, _report_thumbnail
    else:
        run = partial(restore, only=args.only)

    status = 0
    for path in args.paths:
        try:
            result = run(path)
        except (ImproveError, AIError, FormatError, OSError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            status = 1
        else:
            report(path, result)
    return status


if __name__ == "__main__":
    sys.exit(main())
