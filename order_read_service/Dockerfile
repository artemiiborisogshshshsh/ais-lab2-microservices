FROM python:3.12-slim

WORKDIR /app

COPY order_read_service/requirements.txt ./requirements.txt

COPY observability/requirements-tracing.txt .

RUN pip install --no-cache-dir \
    --timeout 120 \
    --retries 10 \
    -r requirements.txt \
    -r requirements-tracing.txt

COPY order_read_service/ ./order_read_service/
COPY observability /app/observability
CMD ["uvicorn", "order_read_service.main:app", \
     "--host", "0.0.0.0", "--port", "8000"]