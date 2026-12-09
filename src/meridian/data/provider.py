"""What every provider adapter tells the rest of Meridian (MER-ACQ-001).

An adapter describes its datasets, licences and request limits, and reports its
health. Everything specific to one vendor stays inside its adapter package.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Protocol

from meridian.data.licensing import LicenceTerms


@dataclass(frozen=True)
class DatasetDescription:
    dataset_id: str
    title: str
    category: str  # "account" (sensitive, encrypted) or "market"
    licence_id: str
    archived: bool
    notes: str = ""


@dataclass(frozen=True)
class ProviderDescription:
    provider_id: str
    title: str
    category: str
    environments: tuple[str, ...]
    authentication: str
    documentation: str
    datasets: tuple[DatasetDescription, ...]
    licences: tuple[LicenceTerms, ...]
    rate_limit: dict
    capabilities: tuple[str, ...]
    limitations: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        data = asdict(self)
        data["licences"] = [lic.to_dict() for lic in self.licences]
        return data


@dataclass
class ValidationReport:
    dataset: str
    records: int = 0
    issues: list[str] = field(default_factory=list)
    fatal: bool = False

    @property
    def status(self) -> str:
        if self.fatal:
            return "invalid"
        return "warnings" if self.issues else "valid"

    def to_dict(self) -> dict:
        return {"dataset": self.dataset, "status": self.status, "records": self.records,
                "issues": list(self.issues)}


class ProviderAdapter(Protocol):
    provider_id: str

    def describe(self) -> ProviderDescription: ...

    def health(self, environment: str) -> dict: ...
