# SesaMCP with Paperless-ngx's config. No code of its own.
ARG SESAMCP=ghcr.io/marceltov/sesamcp:0.3.2
FROM ${SESAMCP}
COPY config/ /config/
