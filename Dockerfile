FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY connectors/ ./connectors/
COPY graph/ ./graph/
COPY chat/ ./chat/
COPY templates/ ./templates/
COPY data/ ./data/
COPY main.py .
COPY app.py .

EXPOSE 5000

CMD ["python", "main.py"]

