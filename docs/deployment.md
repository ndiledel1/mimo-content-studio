# MiMo Content Studio — Deployment Guide

## Overview

This guide covers deploying MiMo Content Studio locally, via Docker, and
on cloud platforms (AWS / GCP). The studio is a Python application that
calls the Xiaomi MiMo V2.5 API — no GPU or local model hosting required.

Part of the **100T Token Creator Program**.

---

## Prerequisites

- Python 3.10+
- A MiMo API key (from the 100T Token Creator Program or xiaomimimo.com)
- 512MB+ RAM (lightweight — no local models)
- Network access to `api.xiaomimimo.com`

---

## 1. Local Deployment

### Quick Start

```bash
# Clone and enter the project
cd /root/mimo-content-studio

# Run the setup script
bash scripts/setup.sh

# Activate the virtual environment
source venv/bin/activate

# Run the pipeline
python -m src.pipeline.orchestrator
```

### Manual Setup

```bash
cd /root/mimo-content-studio

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your MIMO_API_KEY

# Validate configuration
python -c "from src.config import load_config; c = load_config(); print(c.validate() or 'OK')"
```

### Running as a Python Module

```python
from src.pipeline.orchestrator import PipelineOrchestrator
from src.models.schemas import ContentType

orch = PipelineOrchestrator()
package = orch.run(
    topic="The future of renewable energy",
    content_type=ContentType.VIDEO_SCRIPT,
    style="educational",
)
print(orch.export_package(package))
```

---

## 2. Docker Deployment

### Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create output directory
RUN mkdir -p /app/output

# Default command
CMD ["python", "-m", "src.pipeline.orchestrator"]
```

### Build and Run

```bash
# Build the image
docker build -t mimo-content-studio .

# Run with environment variables
docker run --rm \
  -e MIMO_API_KEY="your_key_here" \
  -e MIMO_BASE_URL="https://api.xiaomimimo.com/v1" \
  -v $(pwd)/output:/app/output \
  mimo-content-studio
```

### Docker Compose

```yaml
version: "3.9"
services:
  studio:
    build: .
    environment:
      - MIMO_API_KEY=${MIMO_API_KEY}
      - MIMO_BASE_URL=https://api.xiaomimimo.com/v1
      - OUTPUT_DIR=/app/output
      - LOG_LEVEL=INFO
      - MAX_CONCURRENT_AGENTS=5
    volumes:
      - ./output:/app/output
    restart: unless-stopped
```

```bash
docker compose up
```

---

## 3. AWS Deployment

### Option A: ECS Fargate (Recommended for Batch)

1. **Push Docker image to ECR:**
```bash
aws ecr create-repository --repository-name mimo-content-studio
aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
docker tag mimo-content-studio:latest <account>.dkr.ecr.<region>.amazonaws.com/mimo-content-studio:latest
docker push <account>.dkr.ecr.<region>.amazonaws.com/mimo-content-studio:latest
```

2. **Store API key in Secrets Manager:**
```bash
aws secretsmanager create-secret --name mimo-api-key --secret-string "your_key"
```

3. **Create ECS task definition** referencing the ECR image and secret.

4. **Run on Fargate:**
```bash
aws ecs run-task --cluster mimo-cluster --task-definition mimo-studio \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxx],assignPublicIp=ENABLED}"
```

### Option B: Lambda (For On-Demand Single Runs)

- Package as a Lambda function with a handler wrapper
- Use Lambda's 15-minute timeout for full pipeline runs
- Store output in S3 instead of local filesystem
- Best for event-driven content generation (API Gateway trigger)

### Monitoring (AWS)

- **CloudWatch Logs:** Pipe all pipeline logs
- **CloudWatch Metrics:** Track token usage, duration, error rates
- **X-Ray:** Trace individual agent calls and latency

---

## 4. GCP Deployment

### Option A: Cloud Run (Recommended)

```bash
# Build and push to Artifact Registry
gcloud artifacts repositories create mimo-studio --location=us-central1 --repository-format=docker
gcloud builds submit --tag us-central1-docker.pkg.dev/PROJECT_ID/mimo-studio/app

# Deploy to Cloud Run
gcloud run deploy mimo-studio \
  --image us-central1-docker.pkg.dev/PROJECT_ID/mimo-studio/app \
  --set-env-vars MIMO_BASE_URL=https://api.xiaomimimo.com/v1 \
  --set-secrets MIMO_API_KEY=mimo-api-key:latest \
  --region us-central1 \
  --memory 512Mi \
  --timeout 3600
```

### Option B: Cloud Run Jobs (For Batch)

```bash
gcloud run jobs create mimo-batch \
  --image us-central1-docker.pkg.dev/PROJECT_ID/mimo-studio/app \
  --set-secrets MIMO_API_KEY=mimo-api-key:latest \
  --tasks 10 \
  --parallelism 5 \
  --region us-central1

gcloud run jobs execute mimo-batch
```

### Monitoring (GCP)

- **Cloud Logging:** Automatic with Cloud Run
- **Cloud Monitoring:** Custom metrics for token usage
- **Error Reporting:** Automatic exception tracking

---

## 5. Scaling

### Horizontal Scaling

The studio is stateless between pipeline runs. Scale by running
multiple instances behind a task queue:

```python
# Example with Celery
from celery import Celery

app = Celery("mimo", broker="redis://localhost:6379")

@app.task
def generate_content(topic, content_type, style):
    orch = PipelineOrchestrator()
    package = orch.run(topic, content_type, style)
    return orch.export_package(package)
```

### Concurrent Pipeline Limits

- Set `MAX_CONCURRENT_AGENTS=5` to limit parallel API calls per instance
- Monitor MiMo API rate limits and adjust accordingly
- For the 100T Token Creator Program, check your allocated token quota

### Resource Requirements

| Deployment | CPU | RAM | Notes |
|-----------|-----|-----|-------|
| Single pipeline | 1 core | 256MB | API-bound, minimal local compute |
| 5 concurrent | 2 cores | 512MB | Recommended baseline |
| 10+ concurrent | 4 cores | 1GB | Add rate-limit awareness |

---

## 6. Monitoring & Observability

### Built-in Analytics

The `AnalyticsTracker` writes JSON reports to the output directory:

```bash
output/
├── content_AI_in_Healthcare_20260527_094800.json
├── analytics_report_20260527_094800.json
```

Each report contains:
- Per-agent token counts (input/output)
- API call counts
- Duration per stage
- Cost estimates
- Success/failure status

### Log Configuration

```bash
# In .env
LOG_LEVEL=INFO  # DEBUG for verbose API logging
```

### Health Checks

For container orchestration, use a simple health endpoint:

```python
# Add to your app for Docker/K8s health checks
python -c "from src.config import load_config; c = load_config(); assert not c.validate(); print('healthy')"
```

---

## 7. Security Best Practices

- **Never commit `.env`** — use `.env.example` as a template
- **Use secrets managers** (AWS Secrets Manager, GCP Secret Manager)
- **Rotate API keys** periodically
- **Restrict network access** to `api.xiaomimimo.com` only
- **Run containers as non-root** in production
