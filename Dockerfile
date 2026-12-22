# Ban online tren Hugging Face Spaces (mien phi, CPU 2 nhan, 16 GB RAM). Xem README.md muc "Dua len mang".
FROM python:3.11-slim

# OpenCV can 2 thu vien he thong nay
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face chay container bang user id 1000
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

# PyTorch ban CPU (~200 MB) thay vi ban GPU (vai GB) -> build nhanh, nhe
COPY requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
USER user

ENV PYTHONUNBUFFERED=1 YOLO_CONFIG_DIR=/tmp/Ultralytics
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
