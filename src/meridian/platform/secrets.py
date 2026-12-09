"""Credential storage outside the repository (MER-SEC-003, MER-ACQ-009).

A secret is named by a :class:`SecretRef` (provider, environment, item). It is
read from an environment variable when one is set, otherwise from the desktop
keyring (the freedesktop Secret Service, reached through libsecret). Nothing is
ever read from or written to a file in the repository, and every value read is
registered with the redactor so it cannot appear in output.

Keyring entries use the schema ``org.meridian.Credential`` with the attributes
``service=meridian``, ``provider``, ``environment`` and ``item``.
Environment variables are named ``MERIDIAN_SECRET_<PROVIDER>_<ENVIRONMENT>_<ITEM>``
in upper case with non-alphanumerics as underscores.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Mapping, Protocol

from meridian.platform.redaction import REDACTOR, Redactor


class SecretStoreError(RuntimeError):
    pass


class SecretStoreUnavailable(SecretStoreError):
    pass


@dataclass(frozen=True)
class SecretRef:
    provider: str
    environment: str
    item: str

    def env_var(self) -> str:
        parts = (self.provider, self.environment, self.item)
        return "MERIDIAN_SECRET_" + "_".join(re.sub(r"[^A-Za-z0-9]", "_", p).upper() for p in parts)

    def attributes(self) -> dict[str, str]:
        return {"service": "meridian", "provider": self.provider,
                "environment": self.environment, "item": self.item}

    def label(self) -> str:
        return f"Meridian {self.provider} {self.environment} {self.item.replace('_', ' ')}"


class SecretStore(Protocol):
    def get(self, ref: SecretRef) -> str | None: ...

    def set(self, ref: SecretRef, value: str) -> None: ...

    def delete(self, ref: SecretRef) -> None: ...


class MemorySecretStore:
    """In-memory store for tests."""

    def __init__(self, values: Mapping[SecretRef, str] | None = None) -> None:
        self._values: dict[SecretRef, str] = dict(values or {})

    def get(self, ref: SecretRef) -> str | None:
        return self._values.get(ref)

    def set(self, ref: SecretRef, value: str) -> None:
        self._values[ref] = value

    def delete(self, ref: SecretRef) -> None:
        self._values.pop(ref, None)


class EnvironmentSecretStore:
    """Read-only store over environment variables."""

    def __init__(self, env: Mapping[str, str] | None = None) -> None:
        self._env = os.environ if env is None else env

    def get(self, ref: SecretRef) -> str | None:
        value = self._env.get(ref.env_var())
        return value or None

    def set(self, ref: SecretRef, value: str) -> None:
        raise SecretStoreError("environment variables are read-only for Meridian")

    def delete(self, ref: SecretRef) -> None:
        raise SecretStoreError("environment variables are read-only for Meridian")


class KeyringSecretStore:
    """The desktop keyring through libsecret (PyGObject)."""

    SCHEMA_NAME = "org.meridian.Credential"

    def __init__(self) -> None:
        try:
            import gi

            gi.require_version("Secret", "1")
            from gi.repository import Secret
        except (ImportError, ValueError) as exc:
            raise SecretStoreUnavailable(
                "the desktop keyring is not reachable (libsecret bindings missing)") from exc
        self._secret = Secret
        attr = Secret.SchemaAttributeType.STRING
        self._schema = Secret.Schema.new(
            self.SCHEMA_NAME, Secret.SchemaFlags.NONE,
            {"service": attr, "provider": attr, "environment": attr, "item": attr})

    def get(self, ref: SecretRef) -> str | None:
        try:
            return self._secret.password_lookup_sync(self._schema, ref.attributes(), None)
        except Exception as exc:  # GLib errors carry no secret values
            raise SecretStoreError(f"keyring lookup failed for {ref.label()}: {type(exc).__name__}") from None

    def set(self, ref: SecretRef, value: str) -> None:
        try:
            ok = self._secret.password_store_sync(
                self._schema, ref.attributes(), self._secret.COLLECTION_DEFAULT, ref.label(), value, None)
        except Exception as exc:
            raise SecretStoreError(f"keyring store failed for {ref.label()}: {type(exc).__name__}") from None
        if not ok:
            raise SecretStoreError(f"keyring refused to store {ref.label()}")

    def delete(self, ref: SecretRef) -> None:
        try:
            self._secret.password_clear_sync(self._schema, ref.attributes(), None)
        except Exception as exc:
            raise SecretStoreError(f"keyring delete failed for {ref.label()}: {type(exc).__name__}") from None


class ChainSecretStore:
    """Environment first (an explicit override), then the keyring.

    Writes go to the first writable store. Every value returned is registered
    with the redactor.
    """

    def __init__(self, stores: list[SecretStore], redactor: Redactor = REDACTOR) -> None:
        self._stores = stores
        self._redactor = redactor

    def get(self, ref: SecretRef) -> str | None:
        for store in self._stores:
            value = store.get(ref)
            if value:
                self._redactor.register(value)
                return value
        return None

    def set(self, ref: SecretRef, value: str) -> None:
        self._redactor.register(value)
        for store in self._stores:
            if isinstance(store, EnvironmentSecretStore):
                continue
            store.set(ref, value)
            return
        raise SecretStoreError("no writable secret store is available (desktop keyring not reachable)")

    def delete(self, ref: SecretRef) -> None:
        for store in self._stores:
            if isinstance(store, EnvironmentSecretStore):
                continue
            store.delete(ref)


def default_secret_store() -> ChainSecretStore:
    stores: list[SecretStore] = [EnvironmentSecretStore()]
    try:
        stores.append(KeyringSecretStore())
    except SecretStoreUnavailable:
        pass
    return ChainSecretStore(stores)
