"""Đọc toàn bộ cấu hình từ biến môi trường, có giá trị mặc định để chạy cục bộ."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_NAME = os.getenv("MODEL_NAME", "yolo26n")
MODEL_PATH = Path(os.getenv("MODEL_PATH", BASE_DIR / "models" / f"{MODEL_NAME}.onnx"))
MODEL_THREADS = int(os.getenv("MODEL_THREADS", "1"))
IMAGE_SIZE = int(os.getenv("IMAGE_SIZE", "640"))  # cạnh dài ảnh đưa vào YOLO
VIDEO_SIZE = int(os.getenv("VIDEO_SIZE", "320"))  # nhỏ hơn để video chạy kịp trên CPU
DEFAULT_CONF = float(os.getenv("DEFAULT_CONF", "0.25"))

MAX_IMAGE_MB = float(os.getenv("MAX_IMAGE_MB", "10"))
MAX_VIDEO_MB = float(os.getenv("MAX_VIDEO_MB", "20"))
MAX_VIDEO_SECONDS = float(os.getenv("MAX_VIDEO_SECONDS", "10"))
MAX_VIDEO_WIDTH = int(os.getenv("MAX_VIDEO_WIDTH", "1920"))  # áp dụng cho cạnh dài
MAX_VIDEO_FPS = 60
MAX_IMAGE_PIXELS = 25_000_000
OUTPUT_VIDEO_SIDE = 640  # cạnh dài video kết quả

RESULT_TTL_SECONDS = int(os.getenv("RESULT_TTL_SECONDS", "600"))

# Danh sách origin, cách nhau bằng dấu phẩy. Rỗng = tắt CORS.
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]
