"""The raw archive (MER-ACQ-005, MER-DATA-002, MER-DATA-004).

Original provider responses are kept unchanged so that normalization can be
redone when its code improves. Each archive area is::

    <root>/manifest.jsonl                     one provenance line per stored response
    <root>/<dataset>/<aa>/<address>.json      the response (".enc" when encrypted)
    <root>/documents/<name>.json              normalized documents (".enc" when encrypted)

The address is the SHA-256 of the content, or, in an encrypted area, a keyed
hash of it, so identical responses are stored once and nothing about an
encrypted response can be learned from its name. A response is archived only if
its licence permits retention. Storing the same request again within the same
job adds nothing (idempotent ingestion); a later job that receives identical
content records a new observation of the same blob.
"""

from __future__ import annotations

import fcntl
import gzip
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from meridian.data.licensing import LicenceTerms
from meridian.platform.clock import Clock, iso_utc
from meridian.platform.config import ensure_private_dir, write_private_file
from meridian.platform.crypto import EnvelopeCipher

ARCHIVE_FORMAT = 1  # entries without "compressed" predate compression and are uncompressed


@dataclass(frozen=True)
class ArchiveEntry:
    format: int
    job_id: str
    provider: str
    environment: str
    dataset: str
    endpoint: str
    request_fingerprint: str
    retrieved_at: str
    address: str
    size: int
    encrypted: bool
    licence_id: str
    permissions: dict
    validation_status: str
    subject_ref: str | None = None
    sequence: int = 0
    compressed: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


class RawArchive:
    def __init__(self, root: Path, clock: Clock, cipher: EnvelopeCipher | None = None,
                 compress: bool = False) -> None:
        """``compress`` stores new payloads gzip-compressed (public data: JSON
        shrinks about tenfold). The content address is always that of the
        payload as received, so compression does not change identity."""
        if compress and cipher is not None:
            raise ValueError("an archive is either encrypted or compressed")
        self.root = root
        self._clock = clock
        self._cipher = cipher
        self._compress = compress

    @property
    def encrypted(self) -> bool:
        return self._cipher is not None

    @property
    def _manifest(self) -> Path:
        return self.root / "manifest.jsonl"

    def fingerprint(self, *parts: str) -> str:
        """A request fingerprint; keyed in an encrypted area so that identifiers
        inside the request (an account key) cannot be recovered from it."""
        data = "\x1f".join(parts).encode()
        if self._cipher is not None:
            return self._cipher.keyed_hash("request-fingerprint", data)
        return hashlib.sha256(data).hexdigest()

    def _address(self, payload: bytes) -> str:
        if self._cipher is not None:
            return self._cipher.keyed_hash("content-address", payload)
        return hashlib.sha256(payload).hexdigest()

    def _blob_path(self, dataset: str, address: str, compressed: bool = False) -> Path:
        suffix = ".json.enc" if self._cipher is not None else ".json.gz" if compressed else ".json"
        return self.root / dataset / address[:2] / f"{address}{suffix}"

    def entries(self, dataset: str | None = None) -> list[dict]:
        try:
            lines = self._manifest.read_text().splitlines()
        except FileNotFoundError:
            return []
        entries = [json.loads(line) for line in lines if line.strip()]
        return [e for e in entries if dataset is None or e["dataset"] == dataset]

    def store(self, *, job_id: str, provider: str, environment: str, dataset: str, endpoint: str,
              request_fingerprint: str, payload: bytes, licence: LicenceTerms,
              validation_status: str, subject_ref: str | None = None,
              sequence: int = 0) -> tuple[ArchiveEntry, bool]:
        """Archive one response. Returns the entry and whether anything was added."""
        licence.require("retention")
        ensure_private_dir(self.root)
        lock_fd = os.open(self.root / ".manifest.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            for existing in self.entries(dataset):
                if (existing["job_id"] == job_id
                        and existing["request_fingerprint"] == request_fingerprint
                        and existing.get("sequence", 0) == sequence):
                    return ArchiveEntry(**existing), False
            address = self._address(payload)
            blob = self._blob_path(dataset, address, self._compress)
            if not blob.exists():
                if self._cipher is not None:
                    data = self._cipher.encrypt(payload, address.encode())
                elif self._compress:
                    data = gzip.compress(payload, compresslevel=6, mtime=0)
                else:
                    data = payload
                write_private_file(blob, data)
            entry = ArchiveEntry(
                format=ARCHIVE_FORMAT, job_id=job_id, provider=provider, environment=environment,
                dataset=dataset, endpoint=endpoint, request_fingerprint=request_fingerprint,
                retrieved_at=iso_utc(self._clock.now()), address=address, size=len(payload),
                encrypted=self._cipher is not None, licence_id=licence.licence_id,
                permissions=licence.snapshot(), validation_status=validation_status,
                subject_ref=subject_ref, sequence=sequence, compressed=self._compress)
            fd = os.open(self._manifest, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                os.write(fd, (json.dumps(entry.to_dict(), sort_keys=True) + "\n").encode())
                os.fsync(fd)
            finally:
                os.close(fd)
            return entry, True
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
            os.close(lock_fd)

    def read(self, entry: dict) -> bytes:
        compressed = bool(entry.get("compressed"))
        data = self._blob_path(entry["dataset"], entry["address"], compressed).read_bytes()
        if self._cipher is not None:
            return self._cipher.decrypt(data, entry["address"].encode())
        return gzip.decompress(data) if compressed else data

    def write_document(self, name: str, document: dict) -> Path:
        body = json.dumps(document, indent=1, sort_keys=True, default=str).encode()
        if self._cipher is None:
            path = self.root / "documents" / f"{name}.json"
            write_private_file(path, body)
        else:
            path = self.root / "documents" / f"{name}.json.enc"
            write_private_file(path, self._cipher.encrypt(body, f"document:{name}".encode()))
        return path

    def read_document(self, name: str) -> dict:
        if self._cipher is None:
            return json.loads((self.root / "documents" / f"{name}.json").read_text())
        blob = (self.root / "documents" / f"{name}.json.enc").read_bytes()
        return json.loads(self._cipher.decrypt(blob, f"document:{name}".encode()))

    def usage_bytes(self) -> int:
        if not self.root.exists():
            return 0
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
