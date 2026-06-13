"""Load docker2unraid.yaml connection and project settings."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from docker2unraid import secrets

DEFAULT_CONFIG_NAME = "docker2unraid.yaml"
USER_CONFIG_DIR = Path.home() / ".config" / "docker2unraid"
USER_CONFIG_FILE = USER_CONFIG_DIR / "config.yaml"


@dataclass
class ApiSettings:
    key: str = ""
    url: str = ""
    insecure_tls: bool = False

    def graphql_url(self, host: str) -> str:
        if self.url:
            return self.url
        return f"https://{host}/graphql"


@dataclass
class SshSettings:
    user: str = "root"
    identity_file: str = ""
    password: str = ""


@dataclass
class UnraidSettings:
    host: str = ""
    api: ApiSettings = field(default_factory=ApiSettings)
    ssh: SshSettings = field(default_factory=SshSettings)


@dataclass
class Settings:
    """Resolved settings from docker2unraid.yaml."""

    config_path: Path = field(default_factory=Path)
    unraid: UnraidSettings = field(default_factory=UnraidSettings)
    compose: str = ""
    output: str = "./out"

    def compose_path(self) -> Path:
        path = Path(self.compose).expanduser()
        if path.is_absolute():
            return path
        base = self.config_path.parent if self.config_path else Path.cwd()
        return (base / path).resolve()

    def output_path(self) -> Path:
        path = Path(self.output).expanduser()
        if path.is_absolute():
            return path
        base = self.config_path.parent if self.config_path else Path.cwd()
        return (base / path).resolve()


def find_config(explicit: str | None = None) -> Path:
    """Locate the config file: explicit flag, env, cwd, then user config dir."""
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"config file not found: {path}")
        return path.resolve()

    env_path = os.environ.get("DOCKER2UNRAID_CONFIG", "").strip()
    if env_path:
        path = Path(env_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"DOCKER2UNRAID_CONFIG not found: {path}")
        return path.resolve()

    local = Path.cwd() / DEFAULT_CONFIG_NAME
    if local.is_file():
        return local.resolve()

    if USER_CONFIG_FILE.is_file():
        return USER_CONFIG_FILE.resolve()

    raise FileNotFoundError(
        f"no config found; create {DEFAULT_CONFIG_NAME} in the current directory "
        f"or {USER_CONFIG_FILE} (see docker2unraid.yaml.example)"
    )


def _check_permissions(path: Path, data: dict) -> None:
    """Reject plaintext secrets in a world-readable config file."""
    unraid = data.get("unraid") or {}
    api = unraid.get("api") or {}
    ssh = unraid.get("ssh") or {}
    secret_fields = [api.get("key", ""), ssh.get("password", "")]
    has_plaintext = any(v and not secrets.is_op_reference(str(v)) for v in secret_fields)
    if not has_plaintext:
        return
    try:
        mode = path.stat().st_mode
    except OSError:
        return
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        raise PermissionError(
            f"config {path} contains plaintext secrets but is readable by group/others; "
            "use chmod 600 or store secrets as op:// references"
        )


def load(path: str | None = None) -> Settings:
    """Load and resolve settings from the config file."""
    config_path = find_config(path)
    data = yaml.safe_load(config_path.read_text()) or {}
    _check_permissions(config_path, data)

    settings = Settings(config_path=config_path)
    settings.compose = str(data.get("compose") or "")
    settings.output = str(data.get("output") or "./out")

    if ur := data.get("unraid"):
        settings.unraid.host = str(ur.get("host") or "")
        if api := ur.get("api"):
            raw_key = str(api.get("key") or "")
            settings.unraid.api = ApiSettings(
                key=secrets.resolve(raw_key) if raw_key else "",
                url=str(api.get("url") or ""),
                insecure_tls=bool(api.get("insecure_tls", False)),
            )
        if sh := ur.get("ssh"):
            raw_password = str(sh.get("password") or "")
            settings.unraid.ssh = SshSettings(
                user=str(sh.get("user") or "root"),
                identity_file=str(sh.get("identity_file") or ""),
                password=secrets.resolve(raw_password) if raw_password else "",
            )

    return settings
