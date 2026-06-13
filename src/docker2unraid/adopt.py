"""Template adoption on REPLACE using discovered Unraid state."""

from __future__ import annotations

from dataclasses import dataclass, field

from docker2unraid.compose_loader import Service, compose_docker_access
from docker2unraid.inventory import Container, docker_access_mode
from docker2unraid.unraid.template import Config, Template


@dataclass
class Result:
    service: str
    template: Template
    adopted: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def merge_replace(
    compose_service: str,
    svc: Service,
    existing: Template,
    container: Container | None = None,
) -> Result:
    if existing is None:
        raise ValueError("existing template required for REPLACE")

    out = existing.copy()
    res = Result(service=compose_service, template=out)

    if svc.image:
        res.updated.append(f"Repository → {svc.image}")
        out.repository = svc.image

    if svc.command and svc.command != out.post_args:
        res.updated.append(f"PostArgs → {svc.command}")
        out.post_args = svc.command

    if svc.privileged and not out.privileged:
        res.updated.append("Privileged → true")
        out.privileged = True

    _merge_discovered_runtime(res, svc, container)
    _overlay_compose_env(res, svc, out)
    _overlay_compose_ports(res, svc, out)
    _compare_docker_access(res, svc, container)

    res.adopted.extend(_summarize_adopted(out, container))
    res.template = out
    return res


def template_from_container(container: Container, svc: Service) -> Template:
    """Build a baseline template from docker inspect when no XML exists."""
    t = Template(
        name=container.name,
        repository=svc.image or container.image,
        network=_network_from_container(container),
        shell="sh",
        privileged=svc.privileged,
        post_args=svc.command,
    )
    for key, value in container.env.items():
        t.configs.append(
            Config(
                name=key,
                target=key,
                type="Variable",
                display="always",
                value=value,
                mask=_looks_secret(key),
            )
        )
    for mount in container.mounts:
        dest = str(mount.get("Destination") or mount.get("destination") or "")
        src = str(mount.get("Source") or mount.get("source") or "")
        if not dest or not src:
            continue
        t.configs.append(
            Config(
                name=dest.strip("/").replace("/", " ") or dest,
                target=dest,
                type="Path",
                mode="ro" if mount.get("RW") is False else "rw",
                display="always",
                value=src,
                required=True,
            )
        )
    return t


def _network_from_container(container: Container) -> str:
    mode = container.network_mode or "bridge"
    if mode.startswith("container:"):
        return mode
    if mode not in ("bridge", "host", "none"):
        return mode
    return mode


def _merge_discovered_runtime(res: Result, svc: Service, container: Container | None) -> None:
    if container is None:
        return
    mode = docker_access_mode(container)
    if mode:
        res.adopted.append(f"runtime docker access: {mode}")
    for mount in container.mounts:
        dest = mount.get("Destination") or mount.get("destination")
        src = mount.get("Source") or mount.get("source")
        if dest and src:
            res.adopted.append(f"mount {dest} ← {src}")


def _overlay_compose_env(res: Result, svc: Service, template: Template) -> None:
    by_target = {c.target: c for c in template.configs if c.type == "Variable"}
    for key, value in svc.environment.items():
        if key in by_target:
            existing = by_target[key]
            if existing.value and existing.value != value and not value.startswith("${"):
                res.warnings.append(
                    f"compose env {key} differs from Unraid template; keeping template value"
                )
            continue
        template.configs.append(
            Config(
                name=key,
                target=key,
                type="Variable",
                display="always",
                value=value,
                mask=_looks_secret(key),
            )
        )
        res.added.append(f"Variable {key}")


def _overlay_compose_ports(res: Result, svc: Service, template: Template) -> None:
    by_target = {c.target: c for c in template.configs if c.type == "Port"}
    for port in svc.ports:
        target = port.target or port.published
        if not target:
            continue
        if target in by_target:
            continue
        template.configs.append(
            Config(
                name=f"Port {target}",
                target=target,
                default=port.published or target,
                mode=port.protocol,
                type="Port",
                display="always",
                required=True,
                value=port.published or target,
            )
        )
        res.added.append(f"Port {target}")


def _compare_docker_access(
    res: Result,
    svc: Service,
    container: Container | None,
) -> None:
    discovered = docker_access_mode(container) if container else None
    compose = compose_docker_access(svc)
    if not discovered and not compose:
        return
    if discovered and compose and discovered.split(":", 1)[0] != compose.split(":", 1)[0]:
        res.warnings.append(
            f"compose uses {compose} but Unraid runtime uses {discovered}; "
            "keeping discovered Unraid configuration"
        )
    elif discovered and not compose:
        res.adopted.append(f"preserving discovered docker access ({discovered}) not in compose")
    elif compose and not discovered:
        res.warnings.append(
            f"compose specifies {compose} but running container has no matching runtime wiring"
        )


def _summarize_adopted(template: Template, container: Container | None) -> list[str]:
    lines = [
        f"network={template.network}",
        f"name={template.name}",
    ]
    if container and container.template_path:
        lines.append(f"template={container.template_path}")
    return lines


def _looks_secret(key: str) -> bool:
    lower = key.lower()
    return any(token in lower for token in ("secret", "password", "token", "key"))
