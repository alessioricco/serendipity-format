"""Asking the AI, and checking what can be checked without judging the prose."""

from __future__ import annotations

import re
from typing import Callable, TypeVar

from .ai import Message
from .folder import ImproveError

MAX_ATTEMPTS = 3

Chat = Callable[[list[Message]], str]
T = TypeVar("T")

_THINKING = re.compile(r"\A\s*<think>.*?</think>", re.DOTALL)
_FENCE = re.compile(r"\A```[^\n]*\n(.*?)\n?```\Z", re.DOTALL)
_LINK = re.compile(r"(?:https?://|www\.)[^\s<>\"']+")
_HASHTAG = re.compile(r"#\w+")
_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")


class Unusable(ValueError):
    """An answer that breaks the rules; the message is sent back to the model."""


def clean(answer: str) -> str:
    text = _THINKING.sub("", answer).strip()
    if fenced := _FENCE.match(text):
        text = fenced.group(1)
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def _links(text: str) -> set[str]:
    return {link.rstrip(".,;:!?)]}") for link in _LINK.findall(text)}


def _hashtags(text: str) -> set[str]:
    return set(_HASHTAG.findall(_LINK.sub(" ", text)))


def _numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(_LINK.sub(" ", text)))


_KINDS = (("links", _links), ("hashtags", _hashtags), ("numbers", _numbers))


def missing(text: str, source: str) -> list[str]:
    """Links, hashtags and numbers of `source` that `text` lost."""
    return [f"these {name} are missing: {', '.join(sorted(lost))}"
            for name, find in _KINDS if (lost := find(source) - find(text))]


def invented(text: str, material: str) -> list[str]:
    """Links, hashtags and numbers of `text` that are not in the material."""
    return [f"these {name} are not in the material: {', '.join(sorted(new))}"
            for name, find in _KINDS if (new := find(text) - find(material))]


def ask(chat: Chat, system: str, user: str, read: Callable[[str], T]) -> T:
    """Ask until `read` accepts the answer; it raises Unusable to say what is wrong."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    problem = ""
    for _ in range(MAX_ATTEMPTS):
        text = clean(chat(messages))
        try:
            return read(text)
        except Unusable as exc:
            problem = str(exc)
        messages += [
            {"role": "assistant", "content": text},
            {"role": "user", "content": f"That answer cannot be used: {problem}. Write it again, "
             "following every rule. Answer in the same form, with nothing else."},
        ]
    raise ImproveError(f"no usable answer after {MAX_ATTEMPTS} attempts: {problem}")
