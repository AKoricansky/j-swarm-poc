FROM python:3.12-slim

WORKDIR /app

COPY applications/jarvis-endpoint/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY applications/jarvis-endpoint/src .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--limit-concurrency", "1000"]