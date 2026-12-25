"""Tải mô hình YOLO đã huấn luyện sẵn của Ultralytics và export sang ONNX.

Cách dùng:  python scripts/export_model.py yolo26n models
"""
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO

name = sys.argv[1] if len(sys.argv) > 1 else "yolo26n"
out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "models")
out_dir.mkdir(parents=True, exist_ok=True)

# dynamic=True: cho phép kích thước đầu vào thay đổi (ảnh 640, video 320).
exported = YOLO(f"{name}.pt").export(format="onnx", imgsz=640, dynamic=True)
target = out_dir / f"{name}.onnx"
shutil.move(exported, target)
print("Da tao", target)
