"""Publish templates to Unraid via SCP."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from docker2unraid.config import SshSettings, UnraidSettings

REMOTE_DIR = "/boot/config/plugins/dockerMan/templates-user"


def scp(unraid: UnraidSettings, local_dir: str, dry_run: bool = False) -> None:
    if not unraid.host:
        raise ValueError("unraid.host is required for publish")
    directory = Path(local_dir)
    files = sorted(directory.glob("*.xml"))
    if not files:
        raise FileNotFoundError(f"no .xml files in {local_dir}")

    target = f"{unraid.ssh.user}@{unraid.host}"
    dest = f"{target}:{REMOTE_DIR}/"
    for path in files:
        cmd = _scp_command(unraid.ssh, str(path), dest)
        if dry_run:
            print(f"would scp {path} → {dest}")
            continue
        env = _scp_env(unraid.ssh)
        proc = subprocess.run(cmd, check=False, env=env)
        if proc.returncode != 0:
            raise RuntimeError(f"scp {path.name} failed")
        print(f"published {path.name}")


def _scp_env(ssh: SshSettings) -> dict[str, str] | None:
    if ssh.password:
        return {**os.environ, "SSHPASS": ssh.password}
    return None


def _scp_command(ssh: SshSettings, local_path: str, dest: str) -> list[str]:
    if ssh.password:
        if not shutil.which("sshpass"):
            raise RuntimeError(
                "ssh.password is set but sshpass is not installed; "
                "use pubkey auth (identity_file) or install sshpass"
            )
        cmd = ["sshpass", "-e", "scp"]
    else:
        cmd = ["scp", "-o", "BatchMode=yes"]
        if ssh.identity_file:
            cmd.extend(["-i", os.path.expanduser(ssh.identity_file)])
    cmd.extend([local_path, dest])
    return cmd
