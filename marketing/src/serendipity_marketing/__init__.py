"""Improve the texts of serendipity-format folders before they are uploaded.

This package talks to an AI server, which the format library must never do. It changes a
folder only through that library, so every rule of the format still applies.
"""

from .ai import AIError, Settings, SettingsError, chat, load_settings
from .improve import ImproveError, Result, improve, restore

__version__ = "0.1.0"

__all__ = [
    "AIError",
    "ImproveError",
    "Result",
    "Settings",
    "SettingsError",
    "chat",
    "improve",
    "load_settings",
    "restore",
]
