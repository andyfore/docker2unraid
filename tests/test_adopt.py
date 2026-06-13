from pathlib import Path

from docker2unraid.adopt import merge_replace
from docker2unraid.compose_loader import Service, VolumeMount, compose_docker_access
from docker2unraid.inventory import Container, docker_access_mode
from docker2unraid.unraid.template import load_template

FIXTURE = Path("testdata/fixtures/my-authentik.xml")


def test_merge_updates_image_preserves_template_env():
    existing = load_template(FIXTURE)
    svc = Service(
        name="server",
        image="ghcr.io/goauthentik/server:2026.5.3",
        command="server",
    )
    container = Container(
        name="authentik",
        image="ghcr.io/goauthentik/server",
        env={"DOCKER_HOST": "tcp://dockersocket:2375"},
    )
    result = merge_replace("server", svc, existing, container=container)
    assert result.template.repository == "ghcr.io/goauthentik/server:2026.5.3"
    docker_cfg = next(c for c in result.template.configs if c.target == "DOCKER_HOST")
    assert docker_cfg.value == "tcp://dockersocket:2375"
    assert any("runtime docker access" in line for line in result.adopted)


def test_docker_access_mismatch_warns():
    existing = load_template(FIXTURE)
    svc = Service(
        name="worker",
        image="ghcr.io/goauthentik/server:2026.5.3",
        volumes=[VolumeMount(host_path="/var/run/docker.sock", container_path="/var/run/docker.sock")],
    )
    assert compose_docker_access(svc) == "mount:/var/run/docker.sock"
    container = Container(
        name="authentik-worker",
        image="ghcr.io/goauthentik/server",
        env={"DOCKER_HOST": "tcp://dockersocket:2375"},
    )
    assert docker_access_mode(container) == "env:DOCKER_HOST=tcp://dockersocket:2375"
    result = merge_replace("worker", svc, existing, container=container)
    assert any("keeping discovered Unraid configuration" in w for w in result.warnings)


def test_template_from_container_builds_path_and_env():
    from docker2unraid.adopt import template_from_container

    container = Container(
        name="app",
        image="nginx:alpine",
        env={"FOO": "bar"},
        mounts=[{"Destination": "/data", "Source": "/mnt/user/appdata/app/data", "RW": True}],
        network_mode="sneakers",
    )
    svc = Service(name="app", image="nginx:alpine")
    t = template_from_container(container, svc)
    assert t.network == "sneakers"
    assert any(c.target == "FOO" and c.value == "bar" for c in t.configs)
    assert any(c.target == "/data" and c.value == "/mnt/user/appdata/app/data" for c in t.configs)
