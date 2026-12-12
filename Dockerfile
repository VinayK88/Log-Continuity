FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-service.txt .
RUN python -m pip install --no-cache-dir -r requirements-service.txt && mkdir /state && chown 10001:10001 /state
COPY service.py forecast.py analysis_engine.py benchmark.py studio.py log_continuity.py case_study.py visuals.py template.html evaluation.json example.json ./
ENV REVIEW_DB=/state/runs.sqlite3
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=5s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://localhost:8000/health', timeout=3)"]
CMD ["python", "-m", "uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
