"""Discover running Unraid containers via API and SSH inspect."""

from __future__ import annotations

import json
import shlex
from dataclasses import dataclass, field

from docker2unraid.config import UnraidSettings
from docker2unraid import ssh_remote


@dataclass
class Container:
    name: str
    image: str
    status: str = ""
    state: str = ""
    ports: list[str] = field(default_factory=list)
    network_mode: str = ""
    template_path: str = ""
    is_orphaned: bool = False
    mounts: list[dict] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)
    env: dict[str, str] = field(default_factory=dict)


def discover(unraid: UnraidSettings) -> list[Container]:
    """Build inventory from Unraid API when possible, always enrich via SSH inspect."""
    if not unraid.host:
        return []

    containers: list[Container] = []
    api_error = ""

    if unraid.api.key:
        try:
            from docker2unraid.unraid_api import fetch_containers

            containers = fetch_containers(unraid)
        except Exception as exc:  # noqa: BLE001
            api_error = str(exc)

    if not containers:
        containers = _from_ssh_ps(unraid)
        if api_error:
            for c in containers:
                c.labels.setdefault("_discovery_note", f"API unavailable: {api_error}")

    _enrich_inspect(unraid, containers)
    return containers


def _from_ssh_ps(unraid: UnraidSettings) -> list[Container]:
    remote = "docker ps -a --format '{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}'"
    out = ssh_remote.run(unraid, remote)
    containers: list[Container] = []
    for line in out.strip().splitlines():
        if not line:
            continue
        parts = line.split("|", 3)
        name = parts[0]
        image = parts[1] if len(parts) > 1 else ""
        status = parts[2] if len(parts) > 2 else ""
        ports = parts[3].split(",") if len(parts) > 3 and parts[3] else []
        containers.append(Container(name=name, image=image, status=status, ports=ports))
    return containers


def _enrich_inspect(unraid: UnraidSettings, containers: list[Container]) -> None:
    for container in containers:
        try:
            _apply_inspect(unraid, container)
        except Exception as exc:  # noqa: BLE001
            container.labels["_inspect_error"] = str(exc)


def _apply_inspect(unraid: UnraidSettings, container: Container) -> None:
    cmd = f"docker inspect {shlex.quote(container.name)}"
    raw = ssh_remote.run(unraid, cmd)
    data = json.loads(raw)
    if not data:
        return
    info = data[0]
    cfg = info.get("Config") or {}
    host = info.get("HostConfig") or {}

    env_list = cfg.get("Env") or []
    container.env = _parse_env(env_list)

    if not container.network_mode:
        container.network_mode = str(host.get("NetworkMode") or "")

    inspect_mounts = info.get("Mounts") or []
    if inspect_mounts:
        container.mounts = inspect_mounts

    labels = cfg.get("Labels") or {}
    container.labels.update({str(k): str(v) for k, v in labels.items()})


def _parse_env(env_list: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in env_list:
        if "=" not in item:
            continue
        key, _, value = item.partition("=")
        out[key] = value
    return out


def docker_access_mode(container: Container) -> str | None:
    """Describe how the container reaches Docker, from discovered runtime state."""
    if host := container.env.get("DOCKER_HOST"):
        return f"env:DOCKER_HOST={host}"
    for mount in container.mounts:
        dest = str(mount.get("Destination") or mount.get("destination") or "")
        src = str(mount.get("Source") or mount.get("source") or "")
        if "docker.sock" in dest or "docker.sock" in src:
            return f"mount:{dest or src}"
    return None
