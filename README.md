# docker2unraid

Convert `docker-compose.yml` stacks into Unraid-native Docker templates — with reconcile, adoption on upgrade, and a manual Apply workflow.

**v1 scope:** `plan` → `convert` → optional `publish` → you Apply in the Unraid Docker tab. No automated container lifecycle.

## Quick start

```bash
make build

# Reconcile compose against live Unraid inventory (SSH read-only)
./bin/docker2unraid plan docker-compose.yml --host 10.0.40.10 --config docker2unraid.yaml

# Generate merged XML templates
./bin/docker2unraid convert docker-compose.yml --host 10.0.40.10 --config docker2unraid.yaml -o ./out

# Optional: copy templates to Unraid flash
./bin/docker2unraid publish --host 10.0.40.10 -i ./out --dry-run
```

## Commands

| Command | Description |
|---------|-------------|
| `plan` | Inventory + SKIP/CREATE/REPLACE report; no files written |
| `convert` | Emit `my-*.xml` for services that need deployment |
| `publish` | SCP templates to `/boot/config/plugins/dockerMan/templates-user/` |

## Manual Apply (v1 deploy)

1. Review `plan` output and back up appdata for REPLACE services.
2. Run `convert` (and optionally `publish`).
3. In Unraid **Docker** tab: stop REPLACE containers only; leave SKIP services running.
4. Edit each container → **Apply**, or Add Container from updated template.
5. Verify health and logs.

## Configuration

Copy `docker2unraid.yaml.example` to `docker2unraid.yaml`. Key sections:

- `existing` — services already on Unraid (e.g. shared postgres)
- `replace` — map running container names to compose services
- `docker_socket` — tcp proxy mode (`DOCKER_HOST`) vs socket bind
- `path_aliases` — map compose paths to Unraid appdata layout

## Project layout

```
cmd/docker2unraid/     CLI entrypoint
internal/
  compose/             compose file loading
  config/              docker2unraid.yaml
  inventory/           SSH docker ps (read-only)
  reconcile/           SKIP / CREATE / REPLACE planning
  adopt/               template merge on REPLACE
  unraid/              XML template types
  report/              plan + checklist output
  publish/             SCP to templates-user
testdata/authentik/    reference compose + fixtures
```

## Reference fixture

See `testdata/authentik/` for the Authentik upgrade case (official compose vs Unraid CA template conventions).

## Deferred (post-v1)

- UnraidClaw bootstrap / REST deploy
- Automated `docker run` via SSH
- GraphQL API write operations (stop/remove)

## License

MIT
