"""Encryption at rest for sensitive records (MER-ACQ-012).

:class:`EnvelopeCipher` encrypts with AES-256-GCM. Each blob is
``MAGIC || 12-byte nonce || ciphertext+tag``; the caller supplies associated
data (for example the blob's address) so a blob moved to another name fails to
decrypt. Keyed hashes (HMAC-SHA256 under a sub-key derived per purpose with
HKDF) stand in for identifiers that must be matched but never shown, such as a
brokerage account key.

The 256-bit data key lives in the secret store (desktop keyring), never next
to the data. Losing it makes the encrypted data unreadable: back up the keyring.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from meridian.platform.secrets import SecretRef, SecretStore


class DecryptionError(RuntimeError):
    pass


class EnvelopeCipher:
    MAGIC = b"MRDN\x01"

    def __init__(self, key: bytes) -> None:
        if len(key) != 32:
            raise ValueError("the data key must be 32 bytes")
        self._key = key
        self._aead = AESGCM(self._subkey("encryption"))
        self._subkeys: dict[str, bytes] = {}

    def _subkey(self, purpose: str) -> bytes:
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                    info=f"meridian:{purpose}".encode()).derive(self._key)

    def encrypt(self, plaintext: bytes, aad: bytes) -> bytes:
        nonce = os.urandom(12)
        return self.MAGIC + nonce + self._aead.encrypt(nonce, plaintext, aad)

    def decrypt(self, blob: bytes, aad: bytes) -> bytes:
        if not blob.startswith(self.MAGIC):
            raise DecryptionError("not a Meridian encrypted blob")
        body = blob[len(self.MAGIC):]
        try:
            return self._aead.decrypt(body[:12], body[12:], aad)
        except InvalidTag:
            raise DecryptionError("decryption failed: wrong key, wrong name or altered data") from None

    def keyed_hash(self, purpose: str, data: bytes) -> str:
        key = self._subkeys.get(purpose)
        if key is None:
            key = self._subkeys[purpose] = self._subkey(f"hash:{purpose}")
        return hmac.new(key, data, hashlib.sha256).hexdigest()


def load_or_create_data_key(store: SecretStore, ref: SecretRef) -> bytes:
    """The data key named ``ref``; a new random key is created and stored on first use."""
    encoded = store.get(ref)
    if encoded:
        key = base64.b64decode(encoded)
        if len(key) != 32:
            raise ValueError(f"{ref.label()} is not a 256-bit key")
        return key
    key = os.urandom(32)
    store.set(ref, base64.b64encode(key).decode())
    return key
