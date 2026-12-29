# Forensic CCTV Platform Container
# Pinned to specific Debian Bookworm Python 3.12 digest for reproducible execution

FROM python:3.12-slim@sha256:05a994d2344eb364cc186910f4fc8786a38215f39f00d0acc25bff33a08f4177

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    OPENCV_LOG_LEVEL=ERROR

# Install exact OS dependencies (FFmpeg, Tesseract, libGL for OpenCV)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy pinned python requirements
COPY requirements-pinned.txt .
RUN pip install --no-cache-dir -r requirements-pinned.txt

# Copy application source
COPY cctv_forensics /app/cctv_forensics
COPY pyproject.toml /app/

# Run standalone verifier or API server
EXPOSE 8000
CMD ["uvicorn", "cctv_forensics.api.app:app", "--host", "0.0.0.0", "--port", "8000"]

