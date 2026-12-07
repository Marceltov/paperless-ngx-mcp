---
status: accepted
date: 2026-12-07
decision-makers: Marcel Bruckner
---

# Built on SesaMCP in Go

## Context and Problem Statement

The image is SesaMCP with `config/` in it (ADR 0006). Up to 0.5, SesaMCP's image was its Python service, about 80 MiB of memory per instance. From 0.6.0 the image `ghcr.io/marceltov/sesamcp` is its service in Go: one static binary on an empty image, with the same config file, environment, port, `/data` volume and user. Should this server move to it?

## Decision Outcome

It is built `FROM ghcr.io/marceltov/sesamcp:0.6.0`. The Dockerfile stays a `COPY` of `config/`: the base has no shell, so nothing can `RUN` in it, and nothing here needs to.

- **The tests.** The unit tests drive the app in process with a stand-in for Paperless, which only the Python package can do: they use `sesamcp` 0.6.0 from PyPI, the same release as the image. SesaMCP holds its Go service to the Python one's tools exactly; on this config both list the same 82 tools with the same descriptions. The live tests run against the image, so the Go service is what they test.
- **The seed** needed Python from the SesaMCP image. It runs in uv's image now, its one dependency declared at the top of `dev/seed/seed.py`.
- **The config** loads unchanged: `sesamcp check` accepts it, the version pattern in `openapi.headers` being valid RE2.

### Consequences

- Good: a container takes about 10 MiB of memory instead of about 80.
- Good: the image brings its own healthcheck (`sesamcp healthcheck`).
- Bad: every connector reconnects once. The Go service keeps its logins in `/data/oauth/go` and does not read the Python service's.
- Bad: a compose `healthcheck` that runs `curl` or `python` fails, and `MCP_ALLOWED_HOSTS` no longer admits `localhost` unless it is listed. Both are in the upgrade notes in `docs/configuration.md`.
- Neutral: OpenAPI mode has no MCP sessions; every request stands alone.

### Confirmation

`sesamcp check` on the config with the 0.6.0 image; the image built and serving `/health`; the 49 unit tests on `sesamcp` 0.6.0; the whole suite (78) against a throwaway Paperless-ngx with the image.
