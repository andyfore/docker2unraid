from docker2unraid.inventory import Container, docker_access_mode


def test_docker_access_env():
    c = Container(name="w", image="img", env={"DOCKER_HOST": "tcp://proxy:2375"})
    assert docker_access_mode(c) == "env:DOCKER_HOST=tcp://proxy:2375"


def test_docker_access_mount():
    c = Container(
        name="w",
        image="img",
        mounts=[{"Source": "/var/run/docker.sock", "Destination": "/var/run/docker.sock"}],
    )
    assert docker_access_mode(c) == "mount:/var/run/docker.sock"


def test_docker_access_none():
    assert docker_access_mode(Container(name="w", image="img")) is None
