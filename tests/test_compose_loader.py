from docker2unraid.compose_loader import compose_docker_access, load


def test_load_authentik_compose_fields(tmp_path):
    compose = tmp_path / "compose.yml"
    compose.write_text(
        """
services:
  worker:
    image: ghcr.io/goauthentik/server:2026.5.3
    command: worker
    environment:
      AUTHENTIK_SECRET_KEY: test
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./data:/data
    ports:
      - "9000:9000"
"""
    )
    project = load(str(compose))
    worker = project.services["worker"]
    assert worker.command == "worker"
    assert worker.environment["AUTHENTIK_SECRET_KEY"] == "test"
    assert worker.volumes[0].container_path == "/var/run/docker.sock"
    assert worker.ports[0].target == "9000"
    assert compose_docker_access(worker) == "mount:/var/run/docker.sock"
