"""Encryption at rest and the raw archive (MER-ACQ-005, MER-ACQ-012)."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from meridian.data.archive import RawArchive
from meridian.data.licensing import LicenceTerms, LicenceViolation, Permission
from meridian.platform.crypto import DecryptionError, EnvelopeCipher, load_or_create_data_key
from meridian.platform.secrets import MemorySecretStore, SecretRef
from tests.fakes import FakeClock

KEY = bytes(range(32))
OPEN = LicenceTerms("open", "p", ("d",), "https://example.test/terms", "test", "individual", "n/a",
                    permissions={"retention": Permission.ALLOWED})
UNKNOWN = LicenceTerms("unknown", "p", ("d",), "https://example.test/terms", "test", "individual", "n/a")


class CipherTest(unittest.TestCase):
    def test_round_trip_and_integrity(self):
        cipher = EnvelopeCipher(KEY)
        blob = cipher.encrypt(b"account data", b"name-1")
        self.assertTrue(blob.startswith(EnvelopeCipher.MAGIC))
        self.assertNotIn(b"account data", blob)
        self.assertEqual(cipher.decrypt(blob, b"name-1"), b"account data")
        with self.assertRaises(DecryptionError):
            cipher.decrypt(blob, b"name-2")  # moved to another name
        tampered = blob[:-1] + bytes([blob[-1] ^ 1])
        with self.assertRaises(DecryptionError):
            cipher.decrypt(tampered, b"name-1")
        with self.assertRaises(DecryptionError):
            EnvelopeCipher(bytes(32)).decrypt(blob, b"name-1")  # wrong key

    def test_keyed_hash_is_stable_and_separated_by_purpose(self):
        cipher = EnvelopeCipher(KEY)
        self.assertEqual(cipher.keyed_hash("account", b"x"), EnvelopeCipher(KEY).keyed_hash("account", b"x"))
        self.assertNotEqual(cipher.keyed_hash("account", b"x"), cipher.keyed_hash("content-address", b"x"))
        self.assertNotEqual(cipher.keyed_hash("account", b"x"), hashlib.sha256(b"x").hexdigest())

    def test_data_key_created_once(self):
        store = MemorySecretStore()
        ref = SecretRef("meridian", "local", "broker_data_key")
        first = load_or_create_data_key(store, ref)
        self.assertEqual(len(first), 32)
        self.assertEqual(load_or_create_data_key(store, ref), first)


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "area"
        self.clock = FakeClock()

    def tearDown(self):
        self._tmp.cleanup()

    def store(self, archive, job="acq_1", fingerprint="f1", payload=b'{"a": 1}', licence=OPEN, sequence=0):
        return archive.store(job_id=job, provider="p", environment="e", dataset="d", endpoint="GET /d",
                             request_fingerprint=fingerprint, payload=payload, licence=licence,
                             validation_status="valid", sequence=sequence)

    def blobs(self):
        return [p for p in self.root.rglob("*") if p.is_file() and p.parent.parent.name == "d"]

    def test_content_addressed_and_idempotent(self):
        archive = RawArchive(self.root, self.clock)
        entry, added = self.store(archive)
        self.assertTrue(added)
        self.assertEqual(entry.address, hashlib.sha256(b'{"a": 1}').hexdigest())
        _, again = self.store(archive)
        self.assertFalse(again, "the same request in the same job is stored once")
        _, later = self.store(archive, job="acq_2")
        self.assertTrue(later, "a later job records a new observation")
        self.assertEqual(len(archive.entries()), 2)
        self.assertEqual(len(self.blobs()), 1, "identical content is stored once")
        self.assertEqual(archive.read(archive.entries()[0]), b'{"a": 1}')
        _, page2 = self.store(archive, sequence=1, payload=b'{"a": 2}')
        self.assertTrue(page2)

    def test_provenance_fields(self):
        entry, _ = self.store(RawArchive(self.root, self.clock))
        data = entry.to_dict()
        for name in ("job_id", "provider", "environment", "dataset", "endpoint", "request_fingerprint",
                     "retrieved_at", "address", "licence_id", "permissions", "validation_status"):
            self.assertIn(name, data)
        self.assertEqual(data["permissions"]["retention"], "allowed")
        self.assertEqual(data["permissions"]["model_training"], "unknown")

    def test_encrypted_area(self):
        archive = RawArchive(self.root, self.clock, EnvelopeCipher(KEY))
        payload = b'{"accountId": "84910000"}'
        entry, _ = self.store(archive, payload=payload)
        self.assertNotEqual(entry.address, hashlib.sha256(payload).hexdigest())
        everything = b"".join(p.read_bytes() for p in self.root.rglob("*") if p.is_file())
        self.assertNotIn(b"84910000", everything)
        self.assertEqual(archive.read(entry.to_dict()), payload)
        archive.write_document("snapshot-x", {"balance": "12.5"})
        self.assertEqual(archive.read_document("snapshot-x"), {"balance": "12.5"})
        for path in self.root.rglob("*"):
            mode = path.stat().st_mode & 0o777
            self.assertEqual(mode, 0o700 if path.is_dir() else 0o600, path)

    def test_fingerprint_keyed_in_encrypted_area(self):
        plain = RawArchive(self.root, self.clock).fingerprint("e", "GET /x", "secret-key")
        keyed = RawArchive(self.root, self.clock, EnvelopeCipher(KEY)).fingerprint("e", "GET /x", "secret-key")
        self.assertNotEqual(plain, keyed)

    def test_unknown_retention_is_refused(self):
        archive = RawArchive(self.root, self.clock)
        with self.assertRaises(LicenceViolation):
            self.store(archive, licence=UNKNOWN)
        self.assertFalse(self.root.exists() and any(self.root.iterdir()))

    def test_manifest_lines_are_json(self):
        archive = RawArchive(self.root, self.clock)
        self.store(archive)
        lines = (self.root / "manifest.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(lines[0])["format"], 1)
        self.assertEqual(os.stat(self.root / "manifest.jsonl").st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
