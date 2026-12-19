FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY dbt_project/ ./dbt_project/
COPY data/ ./data/
COPY scripts/ ./scripts/

RUN pip install --no-cache-dir --no-deps .

ENTRYPOINT ["python", "-m", "portable_lakehouse.cli"]
CMD ["doctor"]
