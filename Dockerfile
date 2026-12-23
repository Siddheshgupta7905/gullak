FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GULLAK_DB=/app/data/gullak.sqlite3
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 gullak && mkdir -p /app/data && chown gullak:gullak /app/data
COPY gullak ./gullak
USER gullak
EXPOSE 8000
CMD ["sh","-c","exec uvicorn gullak.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
