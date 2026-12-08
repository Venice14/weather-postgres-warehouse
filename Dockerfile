# 1. Start with an official lightweight Python Linux image
FROM python:3.11-slim

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Copy and install Python & dbt dependencies first (for fast Docker caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Copy your pipeline scripts and dbt project into the container
COPY load_postgres.py .
COPY flow.py .
COPY postgres_dbt/ ./postgres_dbt/

# 5. Run the Prefect + dbt cloud pipeline when the container starts
CMD ["python", "flow.py"]
