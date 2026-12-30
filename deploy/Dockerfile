# Build from the repository root with an explicit version tag (never :latest):
#   docker build -f deploy/Dockerfile --build-arg YOG_VERSION=1.0.0 -t ghcr.io/yog-aguardrailsystem/yog-sidecar:1.0.0 .
# Note: Build verification requires a running Docker daemon.
ARG YOG_VERSION=1.0.0

FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY yog ./yog
RUN cmake -S yog -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --target yogc --parallel

FROM python:3.14-slim
ARG YOG_VERSION=1.0.0
LABEL org.opencontainers.image.title="yog-sidecar" \
      org.opencontainers.image.version="${YOG_VERSION}" \
      org.opencontainers.image.source="https://github.com/yog-AGuardrailSystem/yog_engine" \
      org.opencontainers.image.licenses="Apache-2.0"

RUN groupadd --system --gid 10001 yog \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin yog \
 && mkdir -p /policy /keys /audit \
 && chown 10001:10001 /audit

COPY --from=build /src/build/yogc /usr/local/bin/yogc
COPY yog_platform /app/yog_platform
WORKDIR /app
USER 10001:10001
EXPOSE 8787
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/healthz', timeout=2).read()"]

# Policy bundles, public keys, TLS certs, admin tokens, and audit logs are mounted at runtime.
# Nothing sensitive is baked into the image.
ENTRYPOINT ["python", "-m", "yog_platform", "serve", "--yogc", "/usr/local/bin/yogc", "--host", "0.0.0.0", \
            "--bundle", "/policy/current.yogb", "--pub", "main:/keys/main.pub", "--audit", "/audit/audit.log"]
