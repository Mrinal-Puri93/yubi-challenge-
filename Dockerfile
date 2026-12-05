FROM python:3.12.12-slim@sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

WORKDIR /app

COPY tools-requirements.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r tools-requirements.txt

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src

FROM base AS evaluation

CMD ["/app/.venv/bin/python", "-m", "app.evaluation"]

FROM base AS production

RUN uv sync --frozen --no-dev --extra server --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic

RUN /app/.venv/bin/python -m alembic upgrade head

EXPOSE 8000

CMD ["/app/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
