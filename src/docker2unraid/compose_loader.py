"""Load and normalize docker-compose files."""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.request import urlopen

import yaml
from dotenv import dotenv_values

_ENV_PATTERN = re.compile(
    r"\$\{([^}:]+)(?::-\s*([^}]*))?(?::\?\s*([^}]*))?\}"
)


@dataclass
class VolumeMount:
    host_path: str = ""
    container_path: str = ""
    read_only: bool = False
    named_volume: bool = False


@dataclass
class PortMapping:
    published: str = ""
    target: str = ""
    protocol: str = "tcp"


@dataclass
class Service:
    name: str
    image: str = ""
    container_name: str = ""
    command: str = ""
    environment: dict[str, str] = field(default_factory=dict)
    volumes: list[VolumeMount] = field(default_factory=list)
    ports: list[PortMapping] = field(default_factory=list)
    network: str = ""
    privileged: bool = False


@dataclass
class Project:
    services: dict[str, Service] = field(default_factory=dict)


def _interpolate(value: str, env: dict[str, str]) -> str:
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        default = match.group(2)
        required_msg = match.group(3)
        if key in env and env[key] != "":
            return env[key]
        if required_msg is not None and key not in env:
            raise ValueError(f"required variable {key} is missing: {required_msg.strip()}")
        if default is not None:
            return default
        return os.environ.get(key, match.group(0))

    prev = None
    cur = value
    while prev != cur:
        prev = cur
        cur = _ENV_PATTERN.sub(repl, cur)
    return cur


def _walk_interpolate(obj, env: dict[str, str]):
    if isinstance(obj, dict):
        return {k: _walk_interpolate(v, env) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_walk_interpolate(v, env) for v in obj]
    if isinstance(obj, str):
        return _interpolate(obj, env)
    return obj


def _parse_volume(entry) -> VolumeMount | None:
    if isinstance(entry, str):
        spec = entry.split(":")
        if len(spec) == 1:
            return VolumeMount(host_path=spec[0], container_path=spec[0], named_volume=True)
        if len(spec) == 2:
            return VolumeMount(host_path=spec[0], container_path=spec[1])
        if len(spec) >= 3:
            return VolumeMount(
                host_path=spec[0],
                container_path=spec[1],
                read_only=spec[2] == "ro",
            )
    if isinstance(entry, dict):
        return VolumeMount(
            host_path=str(entry.get("source") or ""),
            container_path=str(entry.get("target") or ""),
            read_only=str(entry.get("read_only", False)).lower() == "true",
            named_volume=entry.get("type") == "volume",
        )
    return None


def _parse_port(entry) -> PortMapping | None:
    if isinstance(entry, int):
        return PortMapping(published=str(entry), target=str(entry))
    if isinstance(entry, str):
        if "/" in entry:
            port, proto = entry.split("/", 1)
        else:
            port, proto = entry, "tcp"
        if ":" in port:
            pub, tgt = port.split(":", 1)
            return PortMapping(published=pub, target=tgt, protocol=proto)
        return PortMapping(published=port, target=port, protocol=proto)
    if isinstance(entry, dict):
        return PortMapping(
            published=str(entry.get("published") or entry.get("host") or ""),
            target=str(entry.get("target") or entry.get("container") or ""),
            protocol=str(entry.get("protocol") or "tcp"),
        )
    return None


def compose_docker_access(svc: Service) -> str | None:
    for vol in svc.volumes:
        if "docker.sock" in vol.container_path or "docker.sock" in vol.host_path:
            return f"mount:{vol.container_path or vol.host_path}"
    if host := svc.environment.get("DOCKER_HOST"):
        return f"env:DOCKER_HOST={host}"
    return None


def _resolve_compose_path(path: str) -> Path:
    if path.startswith(("http://", "https://")):
        with urlopen(path, timeout=30) as response:  # noqa: S310
            body = response.read()
        tmp = tempfile.NamedTemporaryFile(suffix=".yml", delete=False)
        tmp.write(body)
        tmp.close()
        return Path(tmp.name)
    compose_path = Path(path).expanduser()
    if not compose_path.is_file():
        raise FileNotFoundError(f"compose file: {compose_path}")
    return compose_path


def load(path: str) -> Project:
    compose_path = _resolve_compose_path(path)
    env = {
        **os.environ,
        **{k: v or "" for k, v in dotenv_values(compose_path.parent / ".env").items()},
    }
    raw = yaml.safe_load(compose_path.read_text()) or {}
    data = _walk_interpolate(raw, env)

    project = Project()
    for name, svc in (data.get("services") or {}).items():
        if not isinstance(svc, dict):
            continue
        command = svc.get("command")
        if isinstance(command, list):
            command = " ".join(str(x) for x in command)
        environment = svc.get("environment") or {}
        if isinstance(environment, list):
            environment = {
                item.split("=", 1)[0]: item.split("=", 1)[1]
                for item in environment
                if isinstance(item, str) and "=" in item
            }
        environment = {str(k): str(v) for k, v in dict(environment).items()}

        volumes = [v for item in (svc.get("volumes") or []) if (v := _parse_volume(item))]
        ports = [p for item in (svc.get("ports") or []) if (p := _parse_port(item))]

        project.services[name] = Service(
            name=name,
            image=str(svc.get("image") or ""),
            container_name=str(svc.get("container_name") or ""),
            command=str(command or ""),
            environment=environment,
            volumes=volumes,
            ports=ports,
            network=str(svc.get("network_mode") or svc.get("network") or ""),
            privileged=bool(svc.get("privileged", False)),
        )
    return project
