"""Local settings and private file handling.

Meridian keeps its data outside the repository, in a directory readable only by
the user: ``$MERIDIAN_DATA_DIR``, else ``$XDG_DATA_HOME/meridian``, else
``~/.local/share/meridian``.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


def ensure_private_dir(path: Path) -> Path:
    """Create ``path`` and any missing parents, each restricted to the owner (0700).

    ``Path.mkdir(parents=True)`` would create the parents with the default mode,
    so missing ancestors are created one by one.
    """
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    for directory in reversed(missing):
        try:
            directory.mkdir(mode=0o700)
        except FileExistsError:
            pass
        os.chmod(directory, 0o700)
    if path.exists():
        os.chmod(path, 0o700)
    return path


def write_private_file(path: Path, data: bytes) -> None:
    """Atomically replace ``path`` with ``data``, readable only by the owner.

    The content is written to a temporary file in the same directory, flushed to
    disk and renamed over the target, so a reader never sees a partial file and
    an interruption leaves the previous version intact.
    """
    ensure_private_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


@dataclass(frozen=True)
class Settings:
    data_dir: Path

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        if env.get("MERIDIAN_DATA_DIR"):
            base = Path(env["MERIDIAN_DATA_DIR"]).expanduser()
        elif env.get("XDG_DATA_HOME"):
            base = Path(env["XDG_DATA_HOME"]).expanduser() / "meridian"
        else:
            base = Path.home() / ".local" / "share" / "meridian"
        return cls(data_dir=base)

    @property
    def state_dir(self) -> Path:
        """Operational state: rate-limit ledgers, pause flags, provider health."""
        return self.data_dir / "state"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def archive_dir(self) -> Path:
        """Raw and normalized market and reference data."""
        return self.data_dir / "archive"

    @property
    def broker_dir(self) -> Path:
        """Brokerage account data, encrypted and kept apart from market data."""
        return self.data_dir / "broker"
