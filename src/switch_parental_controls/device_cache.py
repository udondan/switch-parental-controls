"""Device list cache for the CLI.

Stores {device_id: device_name} in ~/.config/switch-parental-controls/devices so
commands that require a device ID can:
  - Accept a device name as well as an ID.
  - Auto-select the device when there is only one on the account.
  - Avoid an extra API round-trip on every invocation.

list-devices always overwrites the cache. All other device commands populate it
lazily on first use (from the already-initialized client, no extra API call).
"""

import json
import os
from pathlib import Path

from switch_parental_controls.utils import untrusted_text

from .private_files import private_dir, write_private


def _cache_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config_home / "switch-parental-controls" / "devices"


def load_cache() -> dict[str, str]:
    """Return {device_id: device_name} from the cache file, or {} if absent/corrupt."""
    try:
        data = json.loads(_cache_path().read_text())
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}


def save_cache(devices: dict[str, str]) -> None:
    """Write {device_id: device_name} to the cache file (best-effort; silently ignored on failure).

    The file is private (0600) and so is its directory (0700).
    """
    try:
        path = _cache_path()
        private_dir(path.parent)
        write_private(path, json.dumps(devices, indent=2) + "\n")
    except OSError:
        pass


def devices_from_client(client) -> dict[str, str]:
    """Extract {device_id: device_name} from an initialized NintendoParental client."""
    return {dev_id: dev.name for dev_id, dev in client.devices.items()}


def _match_device(cache: dict[str, str], name_or_id: str) -> str | None:
    """Return the ID of the cached device with this ID or (case-insensitive) name."""
    if name_or_id in cache:
        return name_or_id
    lower = name_or_id.lower()
    return next((dev_id for dev_id, dev_name in cache.items() if dev_name.lower() == lower), None)


def _candidates(cache: dict[str, str]) -> str:
    return ", ".join(f"'{untrusted_text(name)}' ({did})" for did, name in cache.items())


def resolve_device_id(client, name_or_id: str | None) -> str:
    """Return a device_id from a name, ID, or None (auto-select if single device).

    Uses the cache first; if the cache is empty it populates it from the already-
    initialized client (no extra API call — create_client already called update()).

    Raises ValueError with a human-readable message if resolution fails.
    """
    cache = load_cache()

    if not cache:
        cache = devices_from_client(client)
        if cache:
            save_cache(cache)

    if len(cache) == 0:
        raise ValueError("No devices found on this account.")

    if name_or_id is not None:
        dev_id = _match_device(cache, name_or_id)
        if dev_id is None:
            raise ValueError(f"Device '{name_or_id}' not found. Available: {_candidates(cache)}")
        return dev_id

    # No device specified — auto-select if unambiguous
    if len(cache) == 1:
        return next(iter(cache))
    raise ValueError(f"Multiple devices found — pass a name or ID. Available: {_candidates(cache)}")


def find_cached_device_id(name_or_id: str) -> str:
    """Return the device ID for a name or ID, using only the cache.

    Without a cache, the value is taken as a device ID. Raises ValueError if the
    cache doesn't know the device.
    """
    cache = load_cache()
    if not cache:
        return name_or_id
    dev_id = _match_device(cache, name_or_id)
    if dev_id is None:
        raise ValueError(f"Device '{name_or_id}' not found. Known devices: {_candidates(cache)}")
    return dev_id
