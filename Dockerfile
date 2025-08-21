# Use official Python image
FROM python:3.11-slim

# Set workdir
WORKDIR /app

# Copy requirements and source
COPY s3_daily_indexer.py ./

# Install dependencies
RUN pip install boto3

# Entrypoint
ENTRYPOINT ["python", "s3_daily_indexer.py"]
