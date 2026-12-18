FROM python:3.13-slim
WORKDIR /app
COPY apps/api/requirements.txt /app/apps/api/requirements.txt
RUN pip install --no-cache-dir -r /app/apps/api/requirements.txt
COPY contracts /app/contracts
COPY apps/api /app/apps/api
COPY tools/mock_worker /app/tools/mock_worker
COPY intelligence/worker /app/intelligence/worker
WORKDIR /app/apps/api
RUN useradd -r tip && mkdir -p /data/files && chown tip /data/files
USER tip
CMD ["sh", "-c", "alembic upgrade head && uvicorn tip_api.main:create_app --factory --host 0.0.0.0 --port 8000"]
