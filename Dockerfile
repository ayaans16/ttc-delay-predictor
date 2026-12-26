# 1) build the Next.js site to static files
FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN NEXT_TELEMETRY_DISABLED=1 npm run build

# 2) the Python API, which also serves the built site
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8010

WORKDIR /app

COPY requirements-serve.txt .
RUN pip install --no-cache-dir -r requirements-serve.txt

COPY ttc/ ttc/
COPY models/model.joblib models/model.joblib
COPY --from=frontend /frontend/out frontend/out

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/healthz', timeout=4)"

CMD ["sh", "-c", "uvicorn ttc.api:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
