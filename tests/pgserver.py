"""A throwaway PostgreSQL server for the database tests (tests/dbtest_*.py).

Each test module starts its own container from the same image as
deploy/compose.yaml, with its data on a tmpfs and its port published on the
loopback address only, and removes it afterwards. The user's database
(container ``meridian-postgres``) is never touched.
"""

from __future__ import annotations

import secrets
import subprocess
import time

IMAGE = "postgres:18"


class ThrowawayServer:
    def __init__(self) -> None:
        self.name = f"meridian-test-{secrets.token_hex(4)}"
        self.password = secrets.token_urlsafe(24)
        self.port: int | None = None

    def _docker(self, *args: str, check: bool = True, input: str | None = None, env=None):
        return subprocess.run(["docker", *args], capture_output=True, text=True, check=check,
                              input=input, env=env, timeout=180)

    def start(self, wait_seconds: float = 90) -> "ThrowawayServer":
        self._docker("run", "-d", "--rm", "--name", self.name,
                     "-e", f"POSTGRES_PASSWORD={self.password}",
                     "--tmpfs", "/var/lib/postgresql:rw,size=1g",
                     "-p", "127.0.0.1::5432", IMAGE)
        deadline = time.monotonic() + wait_seconds
        while True:
            ready = self._docker("exec", self.name, "pg_isready", "-h", "127.0.0.1", "-U", "postgres",
                                 check=False)
            if ready.returncode == 0:
                break
            if time.monotonic() > deadline:
                self.stop()
                raise RuntimeError(f"test PostgreSQL did not start: {ready.stdout}{ready.stderr}")
            time.sleep(0.5)
        mapping = self._docker("port", self.name, "5432/tcp").stdout.split()[0]
        host, _, port = mapping.rpartition(":")
        if host != "127.0.0.1":
            self.stop()
            raise RuntimeError(f"test PostgreSQL published on {mapping}, expected the loopback address")
        self.port = int(port)
        return self

    def psql(self, user: str, password: str, database: str, script: str):
        """Run ``script`` with psql inside the container (psql meta-commands work)."""
        return self._docker("exec", "-i", "-e", f"PGPASSWORD={password}", self.name,
                            "psql", "-h", "127.0.0.1", "-U", user, "-d", database,
                            "-v", "ON_ERROR_STOP=1", "-q", "-f", "-", check=False, input=script)

    def logs(self) -> str:
        result = self._docker("logs", self.name, check=False)
        return result.stdout + result.stderr

    def stop(self) -> None:
        self._docker("rm", "-f", self.name, check=False)
