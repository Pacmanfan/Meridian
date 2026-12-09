"""Disk budget for everything Meridian stores (decision A-2, ADR-000205).

Two limits apply, and acquisition stops at whichever is reached first:

* the **budget**: the bytes Meridian itself may occupy — its data directory (raw
  archive, broker data, state, jobs) plus its PostgreSQL database;
* the **free-space floor**: the free space that must remain on the filesystem
  that holds the data, whatever else is using the disk.

Sizes are in GiB (2^30 bytes), the unit ``df -h`` shows. The defaults were set
on 2026-12-09 from the workstation's measured disk: one 1.8 TiB filesystem
holding the system, the home directory and Docker, 152 GiB free (92% used). A
50 GiB budget covers the first year of the planned data without backups
(docs/architecture/02-data-architecture.md section 2.9); the 75 GiB floor keeps
the disk at most about 96% full for everything else on it. Both are overridden
with ``MERIDIAN_STORAGE_BUDGET_GIB`` and ``MERIDIAN_STORAGE_FLOOR_GIB``.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

GIB = 1024 ** 3

DEFAULT_BUDGET_GIB = 50
DEFAULT_FLOOR_GIB = 75
WARN_FRACTION = 0.8


class StorageExhausted(RuntimeError):
    """Raised before an acquisition would exceed the budget or the free-space floor."""


@dataclass(frozen=True)
class StorageBudget:
    budget_bytes: int = DEFAULT_BUDGET_GIB * GIB
    floor_bytes: int = DEFAULT_FLOOR_GIB * GIB
    warn_fraction: float = WARN_FRACTION

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "StorageBudget":
        env = os.environ if env is None else env

        def gibibytes(name: str, default: int) -> int:
            raw = env.get(name, "").strip()
            if not raw:
                return default * GIB
            value = float(raw)
            if value <= 0:
                raise ValueError(f"{name} must be positive")
            return int(value * GIB)

        return cls(gibibytes("MERIDIAN_STORAGE_BUDGET_GIB", DEFAULT_BUDGET_GIB),
                   gibibytes("MERIDIAN_STORAGE_FLOOR_GIB", DEFAULT_FLOOR_GIB))


@dataclass
class StorageReport:
    """Usage measured against the budget. ``state`` is ``ok``, ``warning``
    (above 80% of the budget), ``exceeded`` (budget reached) or ``low_disk``
    (free space at or below the floor)."""

    parts: dict[str, int]
    free_bytes: int
    budget: StorageBudget
    notes: list[str] = field(default_factory=list)

    @property
    def used_bytes(self) -> int:
        return sum(self.parts.values())

    def problem(self, incoming: int = 0) -> str | None:
        """Why ``incoming`` more bytes may not be written, or None."""
        if self.free_bytes - incoming <= self.budget.floor_bytes:
            return (f"free disk space {_gb(self.free_bytes)} would fall below the floor of "
                    f"{_gb(self.budget.floor_bytes)}")
        if self.used_bytes + incoming >= self.budget.budget_bytes:
            return (f"Meridian storage {_gb(self.used_bytes)} would exceed its budget of "
                    f"{_gb(self.budget.budget_bytes)}")
        return None

    @property
    def state(self) -> str:
        if self.free_bytes <= self.budget.floor_bytes:
            return "low_disk"
        if self.used_bytes >= self.budget.budget_bytes:
            return "exceeded"
        if self.used_bytes >= self.budget.budget_bytes * self.budget.warn_fraction:
            return "warning"
        return "ok"

    def require_room(self, incoming: int = 0) -> None:
        problem = self.problem(incoming)
        if problem:
            raise StorageExhausted(f"acquisition stopped: {problem} (see `meridian storage`)")

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "used": _gb(self.used_bytes),
            "budget": _gb(self.budget.budget_bytes),
            "free_disk": _gb(self.free_bytes),
            "free_disk_floor": _gb(self.budget.floor_bytes),
            "used_bytes": self.used_bytes,
            "budget_bytes": self.budget.budget_bytes,
            "used_percent_of_budget": round(100 * self.used_bytes / self.budget.budget_bytes, 2),
            "free_disk_bytes": self.free_bytes,
            "free_disk_floor_bytes": self.budget.floor_bytes,
            "parts": dict(self.parts),
            "notes": list(self.notes),
        }


def directory_bytes(path: Path) -> int:
    """Bytes of the regular files under ``path`` (0 if it does not exist)."""
    if not path.exists():
        return 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except FileNotFoundError:  # removed while walking
                pass
    return total


def free_bytes(path: Path) -> int:
    """Free space available to the user on the filesystem holding ``path``
    (its nearest existing ancestor if it does not exist yet)."""
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free


def _gb(value: int) -> str:
    return f"{value / GIB:.1f} GiB"
