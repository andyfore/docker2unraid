# docker2unraid

Convert `docker-compose.yml` stacks into Unraid-native Docker templates — with reconcile, adoption on upgrade, and a manual Apply workflow.

**v1 scope:** `plan` → `convert` → optional `publish` → you Apply in the Unraid Docker tab. No automated container lifecycle.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp docker2unraid.yaml.example docker2unraid.yaml
# Edit host, API key (or op:// ref), SSH user, and compose path
chmod 600 docker2unraid.yaml   # if using plaintext secrets

docker2unraid plan
docker2unraid convert
docker2unraid publish --dry-run
docker2unraid publish
```

All connection and project preferences live in **one config file**. CLI flags are optional overrides only.

## Config file location

Search order:

1. `--config /path/to/file.yaml`
2. `$DOCKER2UNRAID_CONFIG`
3. `./docker2unraid.yaml` (current directory)
4. `~/.config/docker2unraid/config.yaml`

See `docker2unraid.yaml.example` for the full schema.

### Connection settings (`unraid`)

| Field | Description |
|-------|-------------|
| `unraid.host` | Unraid IP or hostname |
| `unraid.api.key` | API key (plaintext or `op://vault/item/field`) |
| `unraid.api.url` | Optional GraphQL URL (default `https://{host}/graphql`) |
| `unraid.ssh.user` | SSH username (default `root`) |
| `unraid.ssh.identity_file` | SSH private key path (pubkey auth, preferred) |
| `unraid.ssh.password` | SSH password if not using pubkey (requires `sshpass`) |

Create a read-only API key on Unraid:

```bash
unraid-api apikey --create \
  --name "docker2unraid read only" \
  --permissions "DOCKER:READ_ANY"
```

### Project settings

| Field | Description |
|-------|-------------|
| `compose` | Path (relative to config file) or URL to `docker-compose.yml` |
| `output` | Local directory for generated XML (default `./out`) |

### Discovery (automatic)

`plan` and `convert` discover the target Unraid host dynamically:

1. **Inventory** — Unraid GraphQL API when `unraid.api.key` is set (`mounts`, `templatePath`, `networkMode`, `labels`); falls back to SSH `docker ps`
2. **Runtime enrichment** — SSH `docker inspect` for environment variables (not exposed by the API)
3. **Template adoption** — on REPLACE, fetch existing XML from `templatePath` via SSH; if missing, build from inspect data
4. **Merge** — overlay compose updates (image, new env/ports) while preserving discovered Unraid paths, env, and docker access wiring

Reconcile actions:

- **SKIP** — shared infrastructure already on Unraid (postgres, redis, docker socket proxy, etc.)
- **REPLACE** — running container matches the compose service by name, `container_name`, or image
- **CREATE** — no matching container found
- **REVIEW** — ambiguous match (multiple containers share the same image)

If compose and discovered runtime disagree on docker access (socket mount vs `DOCKER_HOST`), the tool keeps the **Unraid runtime** configuration and warns in the adoption report.

## Commands

| Command | Description |
|---------|-------------|
| `plan` | Inventory + SKIP/CREATE/REPLACE report; no files written |
| `convert` | Emit `my-*.xml` for services that need deployment |
| `publish` | SCP templates to `/boot/config/plugins/dockerMan/templates-user/` |

Optional arguments:

- `[compose-file]` — overrides `compose` from config for one run
- `--config PATH` — use a non-default config file
- `plan --json` — machine-readable plan
- `publish --dry-run` — print scp commands without copying

## Manual Apply (v1 deploy)

1. Review `plan` output and back up appdata for REPLACE services.
2. Run `convert` (and optionally `publish`).
3. In Unraid **Docker** tab: stop REPLACE containers only; leave SKIP services running.
4. Edit each container → **Apply**, or Add Container from updated template.
5. Verify health and logs.

## Project layout

```
src/docker2unraid/
  cli.py              plan, convert, publish commands
  config.py           docker2unraid.yaml loader + defaults
  secrets.py          op:// reference resolution
  compose_loader.py   docker-compose parsing + URL fetch
  inventory.py        SSH docker ps (read-only)
  reconcile.py        SKIP / CREATE / REPLACE planning
  adopt.py            template merge on REPLACE
  unraid/template.py  XML template read/write
  report.py           plan + checklist output
  publish.py          SCP to templates-user
tests/                pytest
testdata/authentik/   reference compose + fixtures
```

## Development

```bash
make install-dev
make test
make lint
```

## Deferred (post-v1)

- GraphQL API inventory backend
- SSH template fetch via `templatePath` from API
- UnraidClaw bootstrap / REST deploy

## License

MIT
