"""The licence registry (MER-ACQ-006, MER-DATA-009).

Each dataset is covered by a :class:`LicenceTerms` entry that states, for every
use, whether it is Allowed, Prohibited, Conditional or Unknown, and why.
Unknown is never treated as Allowed. A Conditional use is permitted only with
its condition written down, and the code that relies on it must meet that
condition (for example, encrypting what it stores).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Permission(str, Enum):
    ALLOWED = "allowed"
    PROHIBITED = "prohibited"
    CONDITIONAL = "conditional"
    UNKNOWN = "unknown"


USES = (
    "retention",
    "model_training",
    "hosted_ai",
    "local_ai",
    "derived_data",
    "redistribution",
    "automated_trading",
    "non_display",
)


class LicenceViolation(PermissionError):
    pass


@dataclass(frozen=True)
class LicenceTerms:
    licence_id: str
    provider: str
    datasets: tuple[str, ...]
    terms_url: str
    basis: str
    account_type: str
    subscriber_status: str
    agreement_date: str | None = None
    permissions: dict[str, Permission] = field(default_factory=dict)
    conditions: dict[str, str] = field(default_factory=dict)
    cancellation_deletion: str = "unknown"
    request_limits: str = "unknown"
    unresolved: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        unknown_uses = set(self.permissions) - set(USES)
        if unknown_uses:
            raise ValueError(f"unknown licence uses: {sorted(unknown_uses)}")
        for use, permission in self.permissions.items():
            if permission is Permission.CONDITIONAL and not self.conditions.get(use):
                raise ValueError(f"{self.licence_id}: conditional {use} needs its condition")

    def permission(self, use: str) -> Permission:
        if use not in USES:
            raise ValueError(f"unknown licence use {use!r}")
        return self.permissions.get(use, Permission.UNKNOWN)

    def permits(self, use: str) -> bool:
        return self.permission(use) in (Permission.ALLOWED, Permission.CONDITIONAL)

    def require(self, use: str) -> None:
        permission = self.permission(use)
        if permission in (Permission.ALLOWED, Permission.CONDITIONAL):
            return
        raise LicenceViolation(f"{self.licence_id}: {use} is {permission.value}; not permitted")

    def snapshot(self) -> dict:
        """The permissions in force, stored with each archived record."""
        return {use: self.permission(use).value for use in USES}

    def to_dict(self) -> dict:
        return {
            "licence_id": self.licence_id,
            "provider": self.provider,
            "datasets": list(self.datasets),
            "terms_url": self.terms_url,
            "basis": self.basis,
            "agreement_date": self.agreement_date,
            "account_type": self.account_type,
            "subscriber_status": self.subscriber_status,
            "permissions": self.snapshot(),
            "conditions": dict(self.conditions),
            "cancellation_deletion": self.cancellation_deletion,
            "request_limits": self.request_limits,
            "unresolved": list(self.unresolved),
        }
