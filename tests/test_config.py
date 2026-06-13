
import pytest

from docker2unraid import config, secrets


def test_find_config_local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg_file = tmp_path / "docker2unraid.yaml"
    cfg_file.write_text("compose: ./compose.yml\n")
    assert config.find_config() == cfg_file.resolve()


def test_find_config_explicit(tmp_path):
    cfg_file = tmp_path / "custom.yaml"
    cfg_file.write_text("compose: ./compose.yml\n")
    assert config.find_config(str(cfg_file)) == cfg_file.resolve()


def test_load_resolves_paths(tmp_path):
    cfg_file = tmp_path / "docker2unraid.yaml"
    cfg_file.write_text(
        """
compose: stacks/compose.yml
output: artifacts
unraid:
  host: 10.0.0.1
  api:
    key: plain-key
  ssh:
    user: admin
"""
    )
    cfg_file.chmod(0o600)
    settings = config.load(str(cfg_file))
    assert settings.unraid.host == "10.0.0.1"
    assert settings.unraid.api.key == "plain-key"
    assert settings.unraid.ssh.user == "admin"
    assert settings.compose_path() == (tmp_path / "stacks" / "compose.yml").resolve()
    assert settings.output_path() == (tmp_path / "artifacts").resolve()


def test_load_op_reference(monkeypatch, tmp_path):
    cfg_file = tmp_path / "docker2unraid.yaml"
    cfg_file.write_text(
        """
unraid:
  host: h
  api:
    key: op://vault/item/field
"""
    )

    def fake_run(cmd, **kwargs):
        class Result:
            returncode = 0
            stdout = "resolved-secret\n"
            stderr = ""

        return Result()

    monkeypatch.setattr(secrets.shutil, "which", lambda _: "/usr/bin/op")
    monkeypatch.setattr(secrets.subprocess, "run", fake_run)
    settings = config.load(str(cfg_file))
    assert settings.unraid.api.key == "resolved-secret"


def test_plaintext_secrets_reject_world_readable(tmp_path):
    cfg_file = tmp_path / "docker2unraid.yaml"
    cfg_file.write_text(
        """
unraid:
  host: h
  api:
    key: not-an-op-ref
"""
    )
    cfg_file.chmod(0o644)
    with pytest.raises(PermissionError):
        config.load(str(cfg_file))
