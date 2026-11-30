"""Files and directories that only the current user can read.

On Windows, file modes don't restrict other users; the functions still work there,
but the modes have no effect.
"""

import contextlib
import os
import tempfile
from pathlib import Path


def private_dir(path: Path) -> None:
    """Create the directory (and its parents) if needed and set its mode to 0700.

    Only the directory itself is changed; parent directories keep their mode. The
    chmod is needed because mkdir's mode is masked by the umask and an existing
    directory keeps its mode.
    """
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)


def private_dirs(base: Path, path: Path) -> None:
    """Make every directory below base up to and including path private (0700).

    The base directory itself keeps its mode. Path must be inside base.
    """
    current = base
    for part in path.relative_to(base).parts:
        current = current / part
        private_dir(current)


def write_private(path: Path, text: str) -> None:
    """Atomically replace the file with the text, with mode 0600.

    The text is written to a new temp file in the same directory, which mkstemp
    creates with mode 0600, and then renamed over the file. A file that already
    exists with a wider mode is replaced, so it ends up 0600 as well.
    """
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
