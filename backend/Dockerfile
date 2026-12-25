# ---- Giai đoạn 1: export YOLO (.pt) sang ONNX. PyTorch chỉ tồn tại ở giai đoạn này. ----
FROM python:3.12-slim AS exporter
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libxcb1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /export
COPY requirements-export.txt .
RUN pip install --no-cache-dir -r requirements-export.txt
COPY scripts/export_model.py .
ARG MODEL_NAME=yolo26n
RUN python export_model.py "$MODEL_NAME" /export/models

# ---- Giai đoạn 2: image chạy thật, không có PyTorch. ----
FROM python:3.12-slim
# iproute2 cung cấp lệnh ss, dùng cho câu hỏi mạng tuần 2.
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# Copy requirements.txt trước mã nguồn: sửa code không làm mất cache của lớp cài thư viện.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=exporter /export/models ./models
COPY app ./app

RUN useradd --create-home --uid 10001 appuser
USER appuser

ARG MODEL_NAME=yolo26n
ENV MODEL_NAME=$MODEL_NAME HOST=0.0.0.0 PORT=8000 PYTHONUNBUFFERED=1
EXPOSE 8000
# "exec" để uvicorn là PID 1 và nhận được tín hiệu dừng. Render tự đặt biến PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host $HOST --port $PORT"]
