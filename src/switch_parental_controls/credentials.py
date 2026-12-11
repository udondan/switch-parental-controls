"""Persistent credential storage for the CLI.

Token lookup order:
  1. SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN environment variable (highest priority — CI/scripting)
  2. Credentials file (~/.config/switch-parental-controls/credentials)
"""

import os
from pathlib import Path

from switch_parental_controls.private_files import private_dir, write_private


def _credentials_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config_home / "switch-parental-controls" / "credentials"


def load_token() -> str | None:
    """Return the saved session token, or None if not found."""
    path = _credentials_path()
    try:
        token = path.read_text().strip()
        return token or None
    except (OSError, UnicodeDecodeError):
        return None


def save_token(token: str) -> Path:
    """Write the session token to the credentials file and return its path.

    The file gets mode 0600 and its directory 0700, also when they already exist.
    """
    path = _credentials_path()
    private_dir(path.parent)
    write_private(path, token + "\n")
    return path


def delete_token() -> bool:
    """Delete the credentials file. Returns True if it existed, False if it was not found.

    Raises OSError for any other failure (e.g. PermissionError, path is a directory).
    """
    path = _credentials_path()
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
