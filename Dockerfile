# Stage 1: Build React + Vite + Tailwind frontend
FROM node:20-slim AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python FastAPI + CPU PyTorch + YOLO26n + static frontend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# OpenCV & Pillow runtime dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && \
    rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt

# Install CPU-only PyTorch first to keep the Cloud Run container slim and fast
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r backend/requirements.txt

# Copy backend source and built frontend dist
COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Pre-download lightweight YOLO weights (yolo26n.pt with fallback to yolo11n.pt)
# so Cloud Run cold starts do not wait on external weight downloads.
RUN python -c "import sys; sys.path.insert(0, 'backend'); from app.yolo_detector import get_yolo_model; _, info = get_yolo_model(); print('Preloaded:', info)"

EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8080}"]
