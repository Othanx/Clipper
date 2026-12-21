FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY worker/requirements-api.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY worker/ /app/worker/

# Render (and other container hosts) provide PORT at runtime.
CMD ["sh", "-c", "uvicorn worker.clipper_worker.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
