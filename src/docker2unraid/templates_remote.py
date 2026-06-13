"""Fetch Unraid dockerMan template XML over SSH."""

from __future__ import annotations

from docker2unraid.config import UnraidSettings
from docker2unraid import ssh_remote
from docker2unraid.unraid.template import Template, load_template_string


def fetch_template(unraid: UnraidSettings, template_path: str) -> Template:
    if not template_path:
        raise ValueError("template_path is required")
    content = ssh_remote.read_file(unraid, template_path)
    return load_template_string(content)
