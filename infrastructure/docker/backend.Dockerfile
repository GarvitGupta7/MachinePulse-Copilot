FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt \
    && pip install --no-cache-dir "psycopg[binary]>=3.2,<4" \
    && useradd --create-home --uid 10001 appuser

COPY backend/app /app/backend/app
COPY ml /app/ml
COPY data/external/cmapss /app/data/external/cmapss
COPY research/configs/cmapss_fd001.yaml /app/research/configs/cmapss_fd001.yaml
COPY models/metadata/cmapss_fd001_baseline.json /app/models/metadata/cmapss_fd001_baseline.json
COPY models/rul/cmapss_fd001_baseline.joblib /app/models/rul/cmapss_fd001_baseline.joblib
RUN chown -R appuser:appuser /app

USER appuser
WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
