# One image for three jobs: the first setup, the API and the app. docker-compose.yml picks the command.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# Libraries first: they change rarely, so Docker can reuse this step.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# A normal user, not root. Group 0 lets the Airflow container share the data folder.
RUN useradd --uid 10001 --gid 0 --create-home copilot \
 && mkdir -p data/raw data/interim \
 && chown -R copilot:0 data \
 && chmod -R 2775 data
USER copilot

CMD ["uvicorn", "copilot.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
