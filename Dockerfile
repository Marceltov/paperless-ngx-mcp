# SesaMCP's Go service with Paperless-ngx's config. No code of its own, and nothing
# to run here: the base is FROM scratch (no shell), so only COPY works (ADR 0007).
ARG SESAMCP=ghcr.io/marceltov/sesamcp:0.6.0
FROM ${SESAMCP}
COPY config/ /config/
