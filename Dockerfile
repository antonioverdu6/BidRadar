FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable unbuffered logging
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    EXTRACTOR_PROVIDER=chain \
    OLLAMA_MODEL=qwen2.5:1.5b \
    OLLAMA_HOST=http://127.0.0.1:11434

WORKDIR /app

# Install security certificates & minimal dependencies (procps for process control, curl & tar for Ollama)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    tar \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Install Ollama static binary directly into /usr
RUN curl -L https://ollama.com/download/ollama-linux-amd64.tgz -o /tmp/ollama.tgz \
    && tar -C /usr -xzf /tmp/ollama.tgz \
    && rm /tmp/ollama.tgz

# Pre-download the local SLM model (qwen2.5:1.5b) into the Docker image layer (0 API cost, 0 tokens)
RUN ollama serve & \
    SERVER_PID=$! \
    && sleep 4 \
    && ollama pull qwen2.5:1.5b \
    && kill $SERVER_PID \
    && wait $SERVER_PID 2>/dev/null || true

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY src/ ./src/
COPY main.py .

# Run the production auction tracker pipeline with local Ollama
CMD ["python", "main.py"]
