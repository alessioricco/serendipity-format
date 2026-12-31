"""Improve the texts of serendipity-format folders before they are uploaded.

This package talks to an AI server, which the format library must never do. It changes a
folder only through that library, so every rule of the format still applies.
"""

from .ai import AIError, Settings, SettingsError, chat, load_settings
from .folder import ImproveError, Result, restore
from .improve import improve
from .titles import Suggestions, apply, suggest

__version__ = "0.2.0"

__all__ = [
    "AIError",
    "ImproveError",
    "Result",
    "Settings",
    "SettingsError",
    "Suggestions",
    "apply",
    "chat",
    "improve",
    "load_settings",
    "restore",
    "suggest",
]
