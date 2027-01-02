FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# The packages of uv.lock, with their hashes.
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
ENV UV_PROJECT_ENVIRONMENT=/opt/gateway UV_PYTHON_DOWNLOADS=never PATH=/opt/gateway/bin:$PATH
RUN uv sync --frozen --no-dev --no-editable --no-cache && \
    pip uninstall -y -q pip setuptools wheel --root-user-action=ignore && \
    rm /usr/local/bin/uv && useradd --create-home --uid 10001 gateway
# A volume here takes this owner. Without it, the gateway cannot save changes.
RUN install -d -o gateway -g gateway -m 0700 /var/lib/evenbeam-gateway

COPY config/gateway.example.yaml /etc/evenbeam-gateway/gateway.yaml
ENV GATEWAY_CONFIG=/etc/evenbeam-gateway/gateway.yaml \
    GATEWAY_KEYS_FILE=/etc/evenbeam-gateway/keys.yaml

USER gateway
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["evenbeam-gateway", "serve", "--port", "8080"]
