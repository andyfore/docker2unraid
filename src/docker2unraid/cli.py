"""CLI entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import typer

from docker2unraid import compose_loader, config, inventory, report
from docker2unraid.adopt import merge_replace, template_from_container
from docker2unraid.publish import scp as scp_publish
from docker2unraid.reconcile import Action, build
from docker2unraid.templates_remote import fetch_template
from docker2unraid.unraid.template import Template, load_template, template_filename, write_template

app = typer.Typer(
    no_args_is_help=True,
    help="Convert docker-compose stacks to Unraid Docker templates (v1: manual Apply).",
)


def _settings(config_path: str | None) -> config.Settings:
    try:
        return config.load(config_path)
    except FileNotFoundError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _compose_source(settings: config.Settings, compose_override: Path | None) -> str:
    if compose_override is not None:
        return str(compose_override.expanduser())
    if settings.compose:
        return str(settings.compose_path())
    raise typer.BadParameter(
        "compose not configured; set 'compose' in docker2unraid.yaml "
        "or pass a compose file path as an argument"
    )


def _container_map(containers: list[inventory.Container]) -> dict[str, inventory.Container]:
    return {c.name.lower(): c for c in containers}


def _resolve_existing_template(
    settings: config.Settings,
    sp,
    svc,
    container: inventory.Container | None,
) -> Template | None:
    if container and container.template_path:
        try:
            return fetch_template(settings.unraid, container.template_path)
        except Exception as exc:  # noqa: BLE001
            typer.echo(
                f"warn: could not fetch template {container.template_path}: {exc}",
                err=True,
            )

    if container:
        typer.echo(f"building template from discovered runtime state for {container.name}")
        return template_from_container(container, svc)

    fixture = Path("testdata") / "fixtures" / template_filename(sp.match_name)
    if fixture.is_file():
        return load_template(fixture)
    return None


@app.command()
def plan(
    compose_file: Optional[Path] = typer.Argument(
        None,
        help="Optional compose path or URL; overrides config compose",
    ),
    config_path: Optional[str] = typer.Option(
        None,
        "--config",
        help="Config file (default: ./docker2unraid.yaml or ~/.config/docker2unraid/config.yaml)",
    ),
    json_output: bool = typer.Option(False, "--json", help="Emit plan as JSON"),
) -> None:
    """Inventory Unraid and reconcile compose services (no XML written)."""
    settings = _settings(config_path)
    project = compose_loader.load(_compose_source(settings, compose_file))
    containers = inventory.discover(settings.unraid)
    result = build(project, containers)
    result.host = settings.unraid.host
    if json_output:
        report.print_plan_json(sys.stdout, result)
    else:
        report.print_plan(sys.stdout, result)
        report.print_checklist(sys.stdout, result)


@app.command()
def convert(
    compose_file: Optional[Path] = typer.Argument(
        None,
        help="Optional compose path or URL; overrides config compose",
    ),
    config_path: Optional[str] = typer.Option(
        None,
        "--config",
        help="Config file (default: ./docker2unraid.yaml or ~/.config/docker2unraid/config.yaml)",
    ),
) -> None:
    """Generate merged Unraid template XML for CREATE/REPLACE services."""
    settings = _settings(config_path)
    project = compose_loader.load(_compose_source(settings, compose_file))
    containers = inventory.discover(settings.unraid)
    by_name = _container_map(containers)
    result = build(project, containers)
    result.host = settings.unraid.host

    output = settings.output_path()
    report.print_plan(sys.stdout, result)
    output.mkdir(parents=True, exist_ok=True)

    adoption_results = []
    for sp in result.services:
        if sp.action in (Action.SKIP, Action.REVIEW):
            continue
        svc = project.services[sp.compose_service]
        container = by_name.get(sp.match_name.lower()) if sp.match_name else None

        if sp.action == Action.REPLACE:
            existing = _resolve_existing_template(settings, sp, svc, container)
            if existing is None:
                typer.echo(f"skip {sp.compose_service}: no template source for REPLACE", err=True)
                continue
            merged = merge_replace(sp.compose_service, svc, existing, container=container)
            out_path = output / template_filename(merged.template.name)
            write_template(merged.template, out_path)
            typer.echo(f"wrote {out_path}")
            adoption_results.append(merged)
            continue

        name = svc.container_name or sp.compose_service
        baseline = Template(
            version="2",
            name=name,
            repository=svc.image,
            network=container.network_mode if container else "bridge",
            shell="sh",
        )
        out_path = output / template_filename(name)
        write_template(baseline, out_path)
        typer.echo(f"wrote {out_path} (baseline stub)")

    report.print_adoption(sys.stdout, adoption_results)
    report.print_checklist(sys.stdout, result)


@app.command("publish")
def publish(
    config_path: Optional[str] = typer.Option(
        None,
        "--config",
        help="Config file (default: ./docker2unraid.yaml or ~/.config/docker2unraid/config.yaml)",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print scp commands only"),
) -> None:
    """SCP generated templates to Unraid templates-user."""
    settings = _settings(config_path)
    scp_publish(settings.unraid, str(settings.output_path()), dry_run=dry_run)
