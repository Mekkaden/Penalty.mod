# WHAT: Python 3.12 slim Linux image for the FastAPI + YOLO + OpenCV backend.
FROM python:3.12-slim

# WHAT: Install OS-level graphics & video libraries needed by OpenCV on Linux.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# WHAT: Install Python dependencies first (cached by Docker unless requirements.txt changes).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# WHAT: Copy backend source code into /app.
COPY . .

EXPOSE 8000

# WHAT: Listen on 0.0.0.0 so the container accepts requests from outside Docker.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
