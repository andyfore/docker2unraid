"""Unraid GraphQL API client for Docker inventory."""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from typing import Any

from docker2unraid.config import UnraidSettings
from docker2unraid.inventory import Container

CONTAINERS_QUERY = """
query GetDockerContainers {
  docker {
    containers(skipCache: false) {
      names
      image
      status
      state
      templatePath
      isOrphaned
      hostConfig { networkMode }
      mounts
      labels
      ports { privatePort publicPort type }
    }
  }
}
"""


def fetch_containers(unraid: UnraidSettings) -> list[Container]:
    if not unraid.api.key:
        raise ValueError("unraid.api.key is required for API inventory")
    if not unraid.host:
        raise ValueError("unraid.host is required for API inventory")

    url = unraid.api.graphql_url(unraid.host)
    payload = json.dumps({"query": CONTAINERS_QUERY}).encode()
    req = urllib.request.Request(  # noqa: S310
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-api-key": unraid.api.key,
        },
        method="POST",
    )
    ctx = ssl._create_unverified_context() if unraid.api.insecure_tls else None
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:  # noqa: S310
            body = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode() if exc.fp else str(exc)
        raise RuntimeError(f"Unraid API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Unraid API request failed: {exc.reason}") from exc

    if errors := body.get("errors"):
        messages = "; ".join(e.get("message", str(e)) for e in errors)
        raise RuntimeError(f"Unraid API GraphQL error: {messages}")

    raw = body.get("data", {}).get("docker", {}).get("containers") or []
    return [_parse_container(item) for item in raw]


def _parse_container(item: dict[str, Any]) -> Container:
    names = item.get("names") or []
    name = _normalize_name(names[0] if names else "")
    ports = []
    for port in item.get("ports") or []:
        pub = port.get("publicPort")
        priv = port.get("privatePort")
        if pub and priv:
            ports.append(f"{pub}->{priv}/{port.get('type', 'tcp').lower()}")

    mounts = item.get("mounts") or []
    if isinstance(mounts, str):
        mounts = json.loads(mounts)

    labels = item.get("labels") or {}
    if isinstance(labels, str):
        labels = json.loads(labels)

    host_cfg = item.get("hostConfig") or {}
    return Container(
        name=name,
        image=str(item.get("image") or ""),
        status=str(item.get("status") or ""),
        state=str(item.get("state") or ""),
        ports=ports,
        network_mode=str(host_cfg.get("networkMode") or ""),
        template_path=str(item.get("templatePath") or ""),
        is_orphaned=bool(item.get("isOrphaned")),
        mounts=list(mounts) if isinstance(mounts, list) else [],
        labels=dict(labels) if isinstance(labels, dict) else {},
    )


def _normalize_name(name: str) -> str:
    return name.lstrip("/")
