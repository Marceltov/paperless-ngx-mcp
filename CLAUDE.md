# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A standalone MCP server that turns the [Paperless-ngx](https://docs.paperless-ngx.com) REST API into MCP tools. It runs as a **container sidecar** next to a Paperless instance, downloads that instance's OpenAPI spec at startup, and serves the generated tools over streamable **HTTP**. Clients either present their own Paperless API token in the `Authorization` header (forwarded per-request) or log in through OAuth 2.1, where the server trades the Paperless username and password for the user's API token and stores it per client.

It has **no code of its own**: the image is [SesaMCP](https://sesamcp.marceltov.de)'s Go service with `config/` in it (ADR 0006, ADR 0007). Its base is `FROM scratch`: no shell, no Python, no `curl`, so the Dockerfile can only `COPY`. `sesamcp check /config/sesamcp.yaml` in the image says whether a config loads. What the config can't express becomes a feature of SesaMCP, never code here.

## Commands

Development uses `uv` and Docker Compose (at the repo root).

```bash
# Full suite against a fresh, disposable stack (recommended): down -v, build, seed,
# wait for health, pytest, down -v. Falls back to uv's container image without uv.
./run-tests.sh
./run-tests.sh tests/live -q     # extra args pass through to pytest
./run-tests.sh -k upload         # a single test by keyword

# Manual test run . Live tests auto-skip when the stack is down.
uv run pytest
uv run pytest -k test_behaviour_hints

# Seeded dev stack: Paperless on :9190 (admin / paperless-mcp), MCP on :9191.
docker compose up -d --build     # rebuild after any change under config/
docker compose down -v           # reset: the instance lives in volumes

# Live stack: only the MCP, against a REAL Paperless (see .env.live.example), on :9192.
docker compose --env-file .env.live -f docker-compose.live.yaml up -d --build
uv run --env-file .env.live python dev/live-smoke.py   # read-only
```

Docs: `uvx --with mkdocs-material --with 'mkdocs<2' mkdocs serve` (CI builds with `--strict`). User-facing docs live in `docs/`; the README only links there, so document new config and features in `docs/`. `examples/` holds the compose examples embedded in `docs/compose-examples.md`.

Workflows: `publish.yml` pushes `:<branch>` on every branch push and the versioned tags plus a GitHub release on `v*`; `pages.yml` publishes the docs on pushes to `main`. No package cleanup: in a multi-arch image the per-platform manifests are untagged versions, and deleting untagged versions broke every release (MarcelBruckner-Homelab/homelab#720).

## Rules that are easy to break

- **Live tests are pinned to the dev stack** (`localhost:9190` / `:9191`, in `tests/live/_client.py`) and must never read their target from the environment: `.env.live` puts a real instance's `PAPERLESS_URL` and `PAPERLESS_TOKEN` in a developer's shell, and the tests create and delete documents. `test_live_target.py` guards this.
- **Against the live stack, only read.** `dev/live-smoke.py` calls listing and reading tools only; keep it that way.
- **Revoke must not touch Paperless.** Paperless has ONE API token per user, shared by all that user's clients and the web UI. `/api/token/` returns the existing one. Never add a "delete the token on revoke" step, and never expose `/api/token/` or `/api/profile/generate_auth_token/` as tools (`openapi.never_exposed`).
- **Every default tool needs a live test**, or an entry with a reason in `_UNTESTED` in `test_coverage.py`.
- **Queued answers.** Paperless 3.5 and later queue uploads and bulk operations; the guides and instructions tell the model to check `tasks_list`. A live test waits with `done()`.
- **`PAPERLESS_TOKEN_THROTTLE_RATE` is raised in the dev stack** because the suite logs in more than Paperless's default five times a minute. A `429` in a live test usually means that setting got lost.

## Layout

- `config/sesamcp.yaml`: the server. Spec, toolsets, guides, hints, sign-in (username and password traded at `/api/token/`, or a pasted token checked at `/api/profile/`), instructions. A new POST that deletes belongs in `openapi.destructive`.
- `config/overlay.yaml`: what Paperless's spec gets wrong, as an OpenAPI Overlay. `test_every_overlay_action_finds_its_target` fails when a refreshed spec no longer has one.
- `config/paperless-api.openapi.json`: the spec used when the download fails.
- `tests/kit.py`: the app, built by the `sesamcp` Python package at the image's version (the Go service is held to the same tools), with a stand-in for Paperless. `test_tools.py`, `test_sign_in.py`: no network.
- `tests/live/`: against the dev stack; `_client.py` has the pinned target. `test_coverage.py`, `test_live_target.py`: guards.

## Dev fixture

The dev Paperless (`docker-compose.yaml`) is created empty and filled by the one-shot `seed` service running `dev/seed/seed.py` (in uv's image, its dependency inline) through the REST API: 4 correspondents, 4 document types, 5 tags, 1 custom field, and the 6 text files in `dev/seed/documents/`. The MCP container depends on the seed completing. Credentials `admin` / `paperless-ngx-mcp` are committed dev fixtures; never reuse them.

## Diagrams

Mermaid, inline in the docs pages; the architecture flowchart is `docs/diagrams/architecture.mmd`, embedded in two pages via snippets. Check a change with a local `mkdocs serve` in both themes.
