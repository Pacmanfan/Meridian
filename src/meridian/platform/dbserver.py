"""Control of Meridian's PostgreSQL container through Docker Compose (ADR-000205).

Only start, stop and inspect are offered. Removing the container's volume
deletes the database and is deliberately left to a person at a shell.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Callable

CONTAINER = "meridian-postgres"
_REPO_COMPOSE = Path(__file__).resolve().parents[3] / "deploy" / "compose.yaml"


class DockerUnavailable(RuntimeError):
    pass


class DatabaseServerError(RuntimeError):
    pass


Runner = Callable[..., subprocess.CompletedProcess]


class DatabaseServer:
    def __init__(self, compose_file: Path | None = None, run: Runner = subprocess.run) -> None:
        override = os.environ.get("MERIDIAN_COMPOSE_FILE")
        self.compose_file = compose_file or (Path(override) if override else _REPO_COMPOSE)
        self._run = run

    def _docker(self, args: list[str], env_extra: dict[str, str] | None = None,
                timeout: float = 60) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.update(env_extra or {})
        try:
            return self._run(["docker", *args], capture_output=True, text=True, env=env, timeout=timeout)
        except FileNotFoundError:
            raise DockerUnavailable("docker is not installed or not on PATH") from None
        except subprocess.TimeoutExpired:
            raise DatabaseServerError(f"docker {args[0]} did not finish within {timeout:.0f} s") from None

    def _compose(self, args: list[str], env_extra: dict[str, str], timeout: float = 60):
        if not self.compose_file.is_file():
            raise DatabaseServerError(f"compose file not found: {self.compose_file} "
                                      "(set MERIDIAN_COMPOSE_FILE)")
        result = self._docker(["compose", "-f", str(self.compose_file), *args], env_extra, timeout)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip().splitlines()[-3:]
            raise DatabaseServerError(f"docker compose {args[0]} failed: {' | '.join(detail)}")
        return result

    def up(self, superuser_password: str, port: int, wait_seconds: int = 180) -> dict:
        """Start the server (creating it on first use) and wait until it is healthy."""
        env = {"MERIDIAN_PG_SUPERUSER_PASSWORD": superuser_password, "MERIDIAN_DB_PORT": str(port)}
        self._compose(["up", "-d", "--wait", "--wait-timeout", str(wait_seconds)], env,
                      timeout=wait_seconds + 120)
        return self.state()

    def stop(self) -> dict:
        self._compose(["stop"], {}, timeout=120)
        return self.state()

    def state(self) -> dict:
        """``container`` is ``absent``, ``running``, ``exited`` and so on; ``health``
        is the image's readiness check."""
        result = self._docker(["inspect", CONTAINER])
        if result.returncode != 0:
            if "No such object" in (result.stderr or "") or "no such" in (result.stderr or "").lower():
                return {"container": "absent", "health": None, "image": None}
            raise DatabaseServerError(f"docker inspect failed: {(result.stderr or '').strip()[:200]}")
        info = json.loads(result.stdout)[0]
        state = info.get("State", {})
        ports = (info.get("NetworkSettings", {}).get("Ports") or {}).get("5432/tcp") or []
        return {
            "container": state.get("Status", "unknown"),
            "health": (state.get("Health") or {}).get("Status"),
            "image": info.get("Config", {}).get("Image"),
            "published": [f"{p.get('HostIp')}:{p.get('HostPort')}" for p in ports],
            "started_at": state.get("StartedAt"),
        }
