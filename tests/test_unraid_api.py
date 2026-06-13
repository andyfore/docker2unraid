from docker2unraid.unraid_api import _parse_container


def test_parse_container_from_api_payload():
    item = {
        "names": ["/authentik"],
        "image": "ghcr.io/goauthentik/server",
        "status": "Up 2 hours",
        "state": "RUNNING",
        "templatePath": "/boot/config/plugins/dockerMan/templates-user/my-authentik.xml",
        "isOrphaned": False,
        "hostConfig": {"networkMode": "sneakers"},
        "mounts": [{"Source": "/mnt/cache/appdata/authentik/media", "Destination": "/media"}],
        "labels": {"net.unraid.docker.webui": "http://[IP]:9000"},
        "ports": [{"privatePort": 9000, "publicPort": 9000, "type": "TCP"}],
    }
    c = _parse_container(item)
    assert c.name == "authentik"
    assert c.template_path.endswith("my-authentik.xml")
    assert c.network_mode == "sneakers"
    assert c.mounts[0]["Destination"] == "/media"
    assert "9000->9000/tcp" in c.ports[0]
