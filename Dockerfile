# Sesamcp with Paperless-ngx's config. No code of its own.
ARG SESAMCP=ghcr.io/marceltov/sesamcp:0.2.0
FROM ${SESAMCP}
COPY config/ /config/
