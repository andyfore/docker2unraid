from docker2unraid.compose_loader import Project, Service
from docker2unraid.inventory import Container
from docker2unraid.reconcile import Action, build


def test_build_authentik_plan():
    project = Project(
        services={
            "postgresql": Service(name="postgresql", image="postgres:16-alpine"),
            "server": Service(name="server", image="ghcr.io/goauthentik/server:2026.5.3"),
            "worker": Service(name="worker", image="ghcr.io/goauthentik/server:2026.5.3"),
        }
    )
    containers = [
        Container(name="postgresql", image="postgres:17"),
        Container(name="authentik", image="ghcr.io/goauthentik/server"),
        Container(name="authentik-worker", image="ghcr.io/goauthentik/server:2025.8.1"),
    ]
    plan = build(project, containers)
    actions = {s.compose_service: s.action for s in plan.services}
    assert actions["postgresql"] == Action.SKIP
    assert actions["server"] == Action.REPLACE
    assert actions["worker"] == Action.REPLACE


def test_create_when_no_inventory():
    project = Project(
        services={"app": Service(name="app", image="nginx:alpine")}
    )
    plan = build(project, [])
    assert plan.services[0].action == Action.CREATE


def test_review_on_ambiguous_image_match():
    project = Project(
        services={
            "app": Service(name="app", image="ghcr.io/example/service:1.0"),
        }
    )
    containers = [
        Container(name="service-a", image="ghcr.io/example/service:0.9"),
        Container(name="service-b", image="ghcr.io/example/service:0.8"),
    ]
    plan = build(project, containers)
    assert plan.services[0].action == Action.REVIEW
