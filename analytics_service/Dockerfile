
FROM python:3.12-slim

WORKDIR /app

COPY analytics_service/requirements.txt ./requirements.txt
COPY observability/requirements-tracing.txt .

RUN pip install --no-cache-dir \
    --timeout 120 \
    --retries 10 \
    -r requirements.txt \
    -r requirements-tracing.txt

COPY analytics_service/ ./analytics_service/
COPY observability /app/observability

CMD ["uvicorn", "analytics_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
