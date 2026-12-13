FROM python:3.12-slim

ARG BACKEND_PORT
ARG STORAGE_LOCAL_ROOT

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY pyproject.toml ./
RUN uv pip install --system --no-cache .

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN test -n "${STORAGE_LOCAL_ROOT}" && mkdir -p "${STORAGE_LOCAL_ROOT}"

EXPOSE ${BACKEND_PORT}

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host \"${BACKEND_HOST}\" --port \"${BACKEND_PORT}\""]
