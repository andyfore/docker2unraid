"""Resolve secret values from plaintext or 1Password op:// references."""

from __future__ import annotations

import re
import shutil
import subprocess

OP_REF = re.compile(r"^op://")


def is_op_reference(value: str) -> bool:
    return bool(value and OP_REF.match(value.strip()))


def resolve(value: str) -> str:
    """Return a secret value, resolving op:// references via the 1Password CLI."""
    if not value:
        return ""
    stripped = value.strip()
    if not is_op_reference(stripped):
        return stripped
    if not shutil.which("op"):
        raise RuntimeError(
            "1Password reference in config but 'op' CLI not found; "
            "install 1Password CLI or use a plaintext value"
        )
    proc = subprocess.run(
        ["op", "read", stripped],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        msg = proc.stderr.strip() or proc.stdout.strip() or "op read failed"
        raise RuntimeError(f"failed to resolve 1Password secret: {msg}")
    return proc.stdout.rstrip("\n")
