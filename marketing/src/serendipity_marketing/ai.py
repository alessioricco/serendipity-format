"""The AI server: its settings, and one call to its OpenAI-style chat interface."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

URL = "SERENDIPITY_AI_URL"
MODEL = "SERENDIPITY_AI_MODEL"
KEY = "SERENDIPITY_AI_KEY"
DEFAULT_TIMEOUT = 300.0

Message = dict[str, str]


class SettingsError(ValueError):
    """The settings are missing or wrong."""


class AIError(RuntimeError):
    """The AI server could not be reached, or did not give a usable answer."""


@dataclass(frozen=True)
class Settings:
    url: str
    model: str | None = None  # None: the server chooses
    api_key: str | None = field(default=None, repr=False)
    timeout: float = DEFAULT_TIMEOUT


def _read_env(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.removeprefix("export ").split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def load_settings(
    env_file: str | Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Settings:
    """Read the settings from a .env file; environment variables win over it.

    Without `env_file`, `.env` in the current folder is used if it exists.
    """
    path = Path(env_file) if env_file is not None else Path(".env")
    if env_file is not None and not path.is_file():
        raise SettingsError(f"no such settings file: {path}")
    values = _read_env(path) if path.is_file() else {}
    values.update({k: v for k, v in (os.environ if environ is None else environ).items() if v})

    if not values.get(URL):
        raise SettingsError(f"set {URL} in .env or in the environment")
    url = values[URL].rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise SettingsError(f"{URL} must start with http:// or https://")
    return Settings(
        url=url, model=values.get(MODEL) or None, api_key=values.get(KEY) or None, timeout=timeout
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects: urllib would send the API key along to the new address."""

    def redirect_request(self, *args, **kwargs):
        return None


def chat(settings: Settings, messages: list[Message]) -> str:
    """Send the messages and return the text of the answer. Raises AIError."""
    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"
    body: dict[str, object] = {"messages": messages, "stream": False}
    if settings.model:
        body["model"] = settings.model
    try:
        request = urllib.request.Request(
            settings.url + "/chat/completions", data=json.dumps(body).encode("utf-8"), headers=headers
        )
        opener = urllib.request.build_opener(_NoRedirect)
        with opener.open(request, timeout=settings.timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        with exc:
            detail = " ".join(exc.read(2000).decode("utf-8", "replace").split())[:300]
        raise AIError(f"the AI server answered HTTP {exc.code}: {detail or exc.reason}") from None
    except (OSError, ValueError) as exc:  # URLError and timeouts are OSErrors
        raise AIError(f"cannot reach the AI server: {getattr(exc, 'reason', exc)}") from None

    try:
        choice = json.loads(raw)["choices"][0]
        text = choice["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("the AI server's answer is not in the chat format") from None
    if choice.get("finish_reason") == "length":
        raise AIError("the AI server cut the answer short: raise its output or context limit")
    if not isinstance(text, str):
        raise AIError("the AI server's answer has no text")
    return text
