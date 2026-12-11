"""Tests for private_files.py."""

import os
import stat
import sys
from unittest.mock import patch

import pytest

from switch_parental_controls.private_files import private_dir, private_dirs, write_private

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="file modes have no effect on Windows")
pytestmark = pytest.mark.usefixtures("default_umask")


def _mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@posix_only
def test_private_dir_creates_dir_with_0700(tmp_path):
    path = tmp_path / "parent" / "private"
    private_dir(path)
    assert path.is_dir()
    assert _mode(path) == 0o700


@posix_only
def test_private_dir_tightens_existing_dir(tmp_path):
    path = tmp_path / "private"
    path.mkdir(mode=0o755)
    private_dir(path)
    assert _mode(path) == 0o700


@posix_only
def test_private_dir_keeps_mode_of_parent(tmp_path):
    parent = tmp_path / "parent"
    parent.mkdir(mode=0o755)
    private_dir(parent / "private")
    assert _mode(parent) == 0o755


@posix_only
def test_private_dirs_makes_each_level_private(tmp_path):
    (tmp_path / "a").mkdir(mode=0o755)
    private_dirs(tmp_path, tmp_path / "a" / "b" / "c")
    for path in (tmp_path / "a", tmp_path / "a" / "b", tmp_path / "a" / "b" / "c"):
        assert _mode(path) == 0o700


def test_private_dirs_keeps_base_and_rejects_outside_path(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    before = base.stat().st_mode
    private_dirs(base, base / "child")
    assert base.stat().st_mode == before
    with pytest.raises(ValueError):
        private_dirs(base, tmp_path / "other")


@posix_only
def test_write_private_creates_file_with_0600(tmp_path):
    path = tmp_path / "file"
    write_private(path, "content\n")
    assert path.read_text() == "content\n"
    assert _mode(path) == 0o600


@posix_only
def test_write_private_tightens_existing_file(tmp_path):
    path = tmp_path / "file"
    path.write_text("old content that is longer\n")
    os.chmod(path, 0o644)
    write_private(path, "new\n")
    assert path.read_text() == "new\n"
    assert _mode(path) == 0o600


def test_write_private_leaves_no_temp_file(tmp_path):
    path = tmp_path / "file"
    write_private(path, "content\n")
    write_private(path, "other\n")
    assert path.read_text() == "other\n"
    assert os.listdir(tmp_path) == ["file"]


def test_write_private_removes_temp_file_on_failure(tmp_path):
    path = tmp_path / "file"
    path.write_text("old\n")
    with (
        patch("switch_parental_controls.private_files.os.replace", side_effect=OSError("disk full")),
        pytest.raises(OSError, match="disk full"),
    ):
        write_private(path, "new\n")
    assert path.read_text() == "old\n"
    assert os.listdir(tmp_path) == ["file"]
