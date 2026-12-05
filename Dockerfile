FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
RUN apt-get update && apt-get install -y --no-install-recommends build-essential curl && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml .
RUN pip install --no-cache-dir . && pip install --no-cache-dir 'pytest>=8,<9' 'httpx>=0.27,<1'
COPY src ./src
COPY tests ./tests
RUN mkdir -p /data /evidence /artifacts
EXPOSE 8000
CMD ["uvicorn","nvda.main:app","--host","0.0.0.0","--port","8000"]
