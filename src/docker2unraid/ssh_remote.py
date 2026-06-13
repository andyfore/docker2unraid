"""Run commands on Unraid over SSH."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess

from docker2unraid.config import UnraidSettings


def run(unraid: UnraidSettings, remote_command: str) -> str:
    if not unraid.host:
        raise ValueError("unraid.host is required")
    ssh = unraid.ssh
    target = f"{ssh.user}@{unraid.host}"
    cmd = ["ssh", "-o", "ConnectTimeout=10"]
    env: dict[str, str] | None = None

    if ssh.password:
        if not shutil.which("sshpass"):
            raise RuntimeError(
                "ssh.password is set but sshpass is not installed; "
                "use pubkey auth (identity_file) or install sshpass"
            )
        cmd = ["sshpass", "-e", *cmd]
        env = {**os.environ, "SSHPASS": ssh.password}
    else:
        cmd.extend(["-o", "BatchMode=yes"])
        if ssh.identity_file:
            cmd.extend(["-i", os.path.expanduser(ssh.identity_file)])

    cmd.extend([target, remote_command])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, env=env)
    if proc.returncode != 0:
        msg = proc.stderr.strip() or proc.stdout.strip()
        raise RuntimeError(f"ssh ({target}): {msg}")
    return proc.stdout


def read_file(unraid: UnraidSettings, path: str) -> str:
    return run(unraid, f"cat {shlex.quote(path)}")
