FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps curl \
    && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
WORKDIR /app

COPY spark/requirements.txt /app/spark/requirements.txt
RUN pip install --no-cache-dir -r /app/spark/requirements.txt

COPY spark /app/spark

CMD ["python", "/app/spark/jobs/feature_batch_job.py"]
