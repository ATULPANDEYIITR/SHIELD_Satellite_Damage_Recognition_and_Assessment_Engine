FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/shield
COPY pyproject.toml README.md ./
COPY src ./src

ARG SHIELD_EXTRAS=""
RUN if [ -n "${SHIELD_EXTRAS}" ]; then \
        python -m pip install --no-cache-dir ".[${SHIELD_EXTRAS}]"; \
    else \
        python -m pip install --no-cache-dir .; \
    fi \
    && useradd --create-home --uid 10001 shield

WORKDIR /data
USER 10001:10001

ENTRYPOINT ["python", "-m", "shield"]
