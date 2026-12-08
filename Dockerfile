FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 INVARIA_FIXTURE_DIR=/app/fixtures
ARG INVARIA_INSTALL_SEMGREP=true
RUN --mount=type=bind,target=/build \
    apt-get update && \
    if [ "$INVARIA_INSTALL_SEMGREP" = true ]; then \
        apt-get install -y --no-install-recommends antiword git build-essential && \
        python -m venv /opt/semgrep && /opt/semgrep/bin/pip install 'semgrep==1.136.0' && \
        ln -s /opt/semgrep/bin/semgrep /usr/local/bin/semgrep; \
    else \
        apt-get install -y --no-install-recommends antiword build-essential; \
    fi && \
    rm -rf /var/lib/apt/lists/* && \
    pip install -r /build/requirements.lock && \
    cp -R /build /tmp/invaria-build && pip install --no-deps /tmp/invaria-build && \
    python -m invaria.network.build_decoder && \
    cp -R /build/fixtures /app/fixtures && chmod -R a+rX /app/fixtures && \
    rm -rf /tmp/invaria-build && \
    useradd --create-home --uid 10001 scanner && install -d -m 0700 -o scanner -g scanner /app/.data
USER scanner
EXPOSE 8000
CMD ["uvicorn", "invaria.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
