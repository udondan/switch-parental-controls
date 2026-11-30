"""Tests for the credentials file in credentials.py."""

import os
import stat
import sys
from unittest.mock import patch

import pytest

from switch_parental_controls.credentials import delete_token, load_token, save_token

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="file modes have no effect on Windows")


@pytest.fixture(autouse=True)
def credentials_path(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path / "switch-parental-controls" / "credentials"


def test_load_token_missing():
    assert load_token() is None


def test_load_token_empty(credentials_path):
    credentials_path.parent.mkdir(parents=True)
    credentials_path.write_text("\n")
    assert load_token() is None


def test_save_and_load_token(credentials_path):
    assert save_token("secret") == credentials_path
    assert credentials_path.read_text() == "secret\n"
    assert load_token() == "secret"


@pytest.fixture()
def default_umask():
    """Use the common umask 022, which would give 0755 and 0644."""
    old = os.umask(0o022)
    yield
    os.umask(old)


@posix_only
@pytest.mark.usefixtures("default_umask")
def test_save_token_creates_private_dir(credentials_path):
    save_token("secret")
    assert stat.S_IMODE(credentials_path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(credentials_path.stat().st_mode) == 0o600


@posix_only
@pytest.mark.usefixtures("default_umask")
def test_save_token_tightens_existing_dir_and_file(credentials_path):
    credentials_path.parent.mkdir(mode=0o755)
    credentials_path.write_text("old-token\n")
    os.chmod(credentials_path, 0o644)
    save_token("secret")
    assert stat.S_IMODE(credentials_path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(credentials_path.stat().st_mode) == 0o600
    assert load_token() == "secret"


def test_save_token_keeps_old_token_on_failure(credentials_path):
    save_token("old-token")
    with (
        patch("switch_parental_controls.private_files.os.replace", side_effect=OSError("disk full")),
        pytest.raises(OSError),
    ):
        save_token("secret")
    assert load_token() == "old-token"
    assert os.listdir(credentials_path.parent) == ["credentials"]


def test_save_token_overwrites(credentials_path):
    save_token("first-token")
    save_token("second")
    assert load_token() == "second"


def test_delete_token(credentials_path):
    save_token("secret")
    assert delete_token() is True
    assert not credentials_path.exists()


def test_delete_token_missing():
    assert delete_token() is False


def test_delete_token_other_error(credentials_path):
    credentials_path.mkdir(parents=True)
    with pytest.raises(OSError):
        delete_token()
    assert os.path.isdir(credentials_path)
