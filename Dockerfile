FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
# Migrate, load the official dataset (idempotent), then serve the API, MCP and agent together.
CMD alembic -c backend/alembic.ini upgrade head && python -m backend.app.services.dataset_import \
    && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}
