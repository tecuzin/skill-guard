FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    SKILLS_DIR=/app/skills

RUN useradd --create-home --uid 10001 guard \
    && mkdir -p /data && chown guard:guard /data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pipeline ./pipeline
COPY skills ./skills

USER guard
EXPOSE 8787
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/health', timeout=2)"

CMD ["uvicorn", "pipeline.app:app", "--host", "0.0.0.0", "--port", "8787"]
