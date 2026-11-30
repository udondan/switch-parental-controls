"""Tests for historic data cache module."""

import json
import os
import stat
import sys
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from switch_parental_controls.data_cache import (
    clear_data_cache,
    is_current_month,
    load_data_cache,
    save_data_cache,
)

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="file modes have no effect on Windows")


@pytest.fixture(autouse=True)
def isolate_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


# --- is_current_month ---


def test_is_current_month_true():
    """Should return True for the current calendar month."""
    from datetime import datetime
    from unittest.mock import patch

    tz = ZoneInfo("Europe/London")
    with patch("switch_parental_controls.data_cache.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 5, 15, tzinfo=tz)
        assert is_current_month(2026, 5, tz) is True


def test_is_current_month_false_past():
    """Should return False for a past month."""
    from datetime import datetime
    from unittest.mock import patch

    tz = ZoneInfo("Europe/London")
    with patch("switch_parental_controls.data_cache.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 5, 15, tzinfo=tz)
        assert is_current_month(2026, 4, tz) is False


def test_is_current_month_false_future():
    """Should return False for a future month."""
    from datetime import datetime
    from unittest.mock import patch

    tz = ZoneInfo("Europe/London")
    with patch("switch_parental_controls.data_cache.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 5, 15, tzinfo=tz)
        assert is_current_month(2026, 6, tz) is False


def test_is_current_month_different_year():
    """Should return False when year differs."""
    from datetime import datetime
    from unittest.mock import patch

    tz = ZoneInfo("Europe/London")
    with patch("switch_parental_controls.data_cache.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 5, 15, tzinfo=tz)
        assert is_current_month(2025, 5, tz) is False


# --- save_data_cache / load_data_cache round-trip ---


def test_save_and_load_roundtrip():
    """Should persist and restore the cached dict."""
    data = {"overall": {"dailyStats": [{"date": "2026-04-01", "totalTime": 600}]}}
    save_data_cache("device-001", 2026, 4, data)
    loaded = load_data_cache("device-001", 2026, 4)
    assert loaded == data


def test_load_cache_miss():
    """Should return None when no cache file exists."""
    result = load_data_cache("device-001", 2026, 3)
    assert result is None


def test_load_cache_corrupt_json(tmp_path, monkeypatch):
    """Should return None when the cache file contains invalid JSON."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = tmp_path / "switch-parental-controls" / "cache" / "device-001" / "2026-04.json"
    path.parent.mkdir(parents=True)
    path.write_text("not json")
    assert load_data_cache("device-001", 2026, 4) is None


def test_load_cache_non_dict_json(tmp_path, monkeypatch):
    """Should return None when JSON is valid but not a dict."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = tmp_path / "switch-parental-controls" / "cache" / "device-001" / "2026-04.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([1, 2, 3]))
    assert load_data_cache("device-001", 2026, 4) is None


def test_save_creates_parent_dirs(tmp_path, monkeypatch):
    """Should create intermediate directories automatically."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    save_data_cache("new-device", 2025, 12, {"key": "val"})
    path = tmp_path / "switch-parental-controls" / "cache" / "new-device" / "2025-12.json"
    assert path.exists()


def _mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _cache_chain(tmp_path):
    """The directories from switch-parental-controls/ down to the device directory, and the file."""
    app_dir = tmp_path / "switch-parental-controls"
    dirs = [app_dir, app_dir / "cache", app_dir / "cache" / "dev-a"]
    return dirs, dirs[-1] / "2025-12.json"


@posix_only
@pytest.mark.usefixtures("default_umask")
def test_save_creates_private_file_and_dirs(tmp_path):
    save_data_cache("dev-a", 2025, 12, {"key": "val"})
    dirs, path = _cache_chain(tmp_path)
    assert _mode(path) == 0o600
    assert [_mode(d) for d in dirs] == [0o700, 0o700, 0o700]


@posix_only
@pytest.mark.usefixtures("default_umask")
def test_save_tightens_existing_file_and_dirs(tmp_path):
    dirs, path = _cache_chain(tmp_path)
    dirs[-1].mkdir(parents=True, mode=0o755)
    for d in dirs:
        os.chmod(d, 0o755)
    path.write_text("{}\n")
    os.chmod(path, 0o644)
    save_data_cache("dev-a", 2025, 12, {"key": "val"})
    assert _mode(path) == 0o600
    assert [_mode(d) for d in dirs] == [0o700, 0o700, 0o700]
    assert load_data_cache("dev-a", 2025, 12) == {"key": "val"}


@posix_only
@pytest.mark.usefixtures("default_umask")
def test_save_keeps_mode_of_config_home(tmp_path):
    os.chmod(tmp_path, 0o755)
    save_data_cache("dev-a", 2025, 12, {"key": "val"})
    assert _mode(tmp_path) == 0o755


# --- clear_data_cache ---


def _populate(device_id, entries):
    for year, month in entries:
        save_data_cache(device_id, year, month, {"dummy": True})


def test_clear_all():
    """Should delete all cached files and return correct count."""
    _populate("dev-a", [(2026, 1), (2026, 2)])
    _populate("dev-b", [(2026, 3)])
    n = clear_data_cache()
    assert n == 3
    assert load_data_cache("dev-a", 2026, 1) is None
    assert load_data_cache("dev-b", 2026, 3) is None


def test_clear_by_device():
    """Should only delete files for the specified device."""
    _populate("dev-a", [(2026, 1), (2026, 2)])
    _populate("dev-b", [(2026, 1)])
    n = clear_data_cache(device_id="dev-a")
    assert n == 2
    assert load_data_cache("dev-a", 2026, 1) is None
    assert load_data_cache("dev-b", 2026, 1) is not None


def test_clear_by_year():
    """Should only delete files for the specified year."""
    _populate("dev-a", [(2025, 12), (2026, 1)])
    n = clear_data_cache(year=2025)
    assert n == 1
    assert load_data_cache("dev-a", 2025, 12) is None
    assert load_data_cache("dev-a", 2026, 1) is not None


def test_clear_by_year_and_month():
    """Should only delete the file for the exact year+month."""
    _populate("dev-a", [(2026, 1), (2026, 2)])
    n = clear_data_cache(year=2026, month=1)
    assert n == 1
    assert load_data_cache("dev-a", 2026, 1) is None
    assert load_data_cache("dev-a", 2026, 2) is not None


def test_clear_by_device_and_month():
    """Should filter by both device and year+month."""
    _populate("dev-a", [(2026, 1)])
    _populate("dev-b", [(2026, 1)])
    n = clear_data_cache(device_id="dev-a", year=2026, month=1)
    assert n == 1
    assert load_data_cache("dev-a", 2026, 1) is None
    assert load_data_cache("dev-b", 2026, 1) is not None


def test_clear_empty_cache():
    """Should return 0 when no cache exists."""
    assert clear_data_cache() == 0


def test_clear_no_match():
    """Should return 0 when filters match nothing."""
    _populate("dev-a", [(2026, 4)])
    assert clear_data_cache(year=2025) == 0


def test_clear_removes_empty_device_dir(tmp_path, monkeypatch):
    """Should remove device directory when it becomes empty after clearing."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _populate("dev-a", [(2026, 1)])
    clear_data_cache(device_id="dev-a")
    device_dir = tmp_path / "switch-parental-controls" / "cache" / "dev-a"
    assert not device_dir.exists()


def test_save_ignores_write_errors():
    """Should silently skip caching if the file can't be written."""
    with patch("switch_parental_controls.private_files.os.replace", side_effect=OSError("read-only")):
        save_data_cache("dev-a", 2026, 1, {"dummy": True})
    assert load_data_cache("dev-a", 2026, 1) is None


def test_clear_unknown_device():
    """Should return 0 for a device without a cache directory."""
    _populate("dev-a", [(2026, 1)])
    assert clear_data_cache(device_id="dev-b") == 0


def test_clear_ignores_listing_errors():
    """Should return 0 if the cache directory can't be listed."""
    from unittest.mock import patch

    _populate("dev-a", [(2026, 1)])
    with patch("pathlib.Path.iterdir", side_effect=OSError("denied")):
        assert clear_data_cache() == 0


def test_clear_ignores_delete_errors():
    """Should skip files that can't be deleted and keep their directory."""
    from unittest.mock import patch

    _populate("dev-a", [(2026, 1)])
    with patch("pathlib.Path.unlink", side_effect=OSError("denied")):
        assert clear_data_cache() == 0
    assert load_data_cache("dev-a", 2026, 1) == {"dummy": True}


def test_clear_ignores_rmdir_errors(tmp_path):
    """Should keep going if an empty device directory can't be removed."""
    from unittest.mock import patch

    _populate("dev-a", [(2026, 1)])
    with patch("pathlib.Path.rmdir", side_effect=OSError("busy")):
        assert clear_data_cache() == 1
    assert (tmp_path / "switch-parental-controls" / "cache" / "dev-a").is_dir()
