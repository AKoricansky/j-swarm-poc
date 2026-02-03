FROM python:3.12-slim

WORKDIR /app

# Copy and install app
COPY applications/jarvis-core/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY applications/jarvis-core/src .
COPY applications/jarvis-core/tools ./tools

CMD ["python", "worker.py"]
