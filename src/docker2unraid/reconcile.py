"""Reconcile compose services against Unraid inventory (dynamic, no manual overrides)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from docker2unraid.compose_loader import Project, Service
from docker2unraid.inventory import Container

_SHARED_INFRA = (
    "postgres",
    "redis",
    "mariadb",
    "mysql",
    "mongodb",
    "dockersocket",
    "docker-socket",
    "socket-proxy",
    "socket_proxy",
)


class Action(str, Enum):
    SKIP = "SKIP"
    CREATE = "CREATE"
    REPLACE = "REPLACE"
    REVIEW = "REVIEW"


@dataclass
class ServicePlan:
    compose_service: str
    action: Action = Action.REVIEW
    match_name: str = ""
    match_image: str = ""
    reason: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class Plan:
    host: str = ""
    services: list[ServicePlan] = field(default_factory=list)


def build(project: Project, containers: list[Container]) -> Plan:
    plan = Plan(services=[])
    claimed: set[str] = set()

    for name, svc in project.services.items():
        sp = ServicePlan(compose_service=name)
        match, ambiguous = _find_match(name, svc, containers, claimed)

        if match is None:
            if ambiguous:
                sp.action = Action.REVIEW
                sp.reason = "multiple possible container matches — review before proceeding"
                sp.warnings.append(ambiguous)
            else:
                sp.action = Action.CREATE
                sp.reason = "no matching container on Unraid"
            plan.services.append(sp)
            continue

        claimed.add(match.name.lower())
        sp.match_name = match.name
        sp.match_image = match.image

        if _is_shared_infra(name, svc.image, match):
            sp.action = Action.SKIP
            sp.reason = "shared infrastructure already running on Unraid"
        else:
            sp.action = Action.REPLACE
            sp.reason = "matched running container; upgrade/replace"
            if name.lower() != match.name.lower() and not (
                svc.container_name and svc.container_name.lower() == match.name.lower()
            ):
                sp.warnings.append(
                    f'compose service "{name}" maps to container "{match.name}" by image/name heuristics'
                )

        plan.services.append(sp)

    return plan


def _normalize_repo(image: str) -> str:
    if not image:
        return ""
    base = image.split("@")[0]
    last_slash = base.rfind("/")
    last_colon = base.rfind(":")
    if last_colon > last_slash:
        base = base[:last_colon]
    return base.lower()


def _find_match(
    service_name: str,
    svc: Service,
    containers: list[Container],
    claimed: set[str],
) -> tuple[Container | None, str]:
    available = [c for c in containers if c.name.lower() not in claimed]

    if svc.container_name:
        for c in available:
            if c.name.lower() == svc.container_name.lower():
                return c, ""

    for c in available:
        if c.name.lower() == service_name.lower():
            return c, ""

    repo = _normalize_repo(svc.image)
    if repo:
        repo_matches = [c for c in available if _normalize_repo(c.image) == repo]
        if len(repo_matches) == 1:
            return repo_matches[0], ""
        if len(repo_matches) > 1:
            picked = _disambiguate(service_name, svc.container_name, repo_matches)
            if picked:
                return picked, ""
            names = ", ".join(c.name for c in repo_matches)
            return None, f"image {repo} matches containers: {names}"

    if repo:
        partial = [
            c
            for c in available
            if repo in _normalize_repo(c.image) or _normalize_repo(c.image) in repo
        ]
        if len(partial) == 1:
            return partial[0], ""

    token = service_name.lower()
    if token:
        name_matches = [
            c
            for c in available
            if token in c.name.lower() or c.name.lower() in token
        ]
        if len(name_matches) == 1:
            return name_matches[0], ""

    return None, ""


def _disambiguate(
    service_name: str,
    container_name: str,
    candidates: list[Container],
) -> Container | None:
    if container_name:
        for c in candidates:
            if c.name.lower() == container_name.lower():
                return c

    service_lower = service_name.lower()
    if "worker" in service_lower:
        workers = [c for c in candidates if "worker" in c.name.lower()]
        if len(workers) == 1:
            return workers[0]

    if service_lower in ("server", "web", "app", "frontend"):
        non_workers = [c for c in candidates if "worker" not in c.name.lower()]
        if len(non_workers) == 1:
            return non_workers[0]

    for c in candidates:
        if service_lower in c.name.lower():
            return c

    return None


def _is_shared_infra(service_name: str, image: str, match: Container) -> bool:
    haystack = f"{service_name} {image} {match.name} {match.image}".lower()
    haystack = re.sub(r"[^a-z0-9]+", " ", haystack)
    return any(token in haystack for token in _SHARED_INFRA)
