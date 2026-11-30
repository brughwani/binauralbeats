FROM python:3.11-slim

# Install FFmpeg and clean system fonts for HUD typography
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies (skip imageio-ffmpeg if system ffmpeg is present, or install all)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Run in unbuffered mode for real-time container logs
ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py", "--mode", "youtube"]
