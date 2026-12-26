"""API phát hiện đối tượng. Tài liệu tự sinh tại /docs."""
import base64
import io
import logging
import re
import tempfile
import threading
import time
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError

from . import config
from .detector import Detector, draw
from .video import VideoRejected, process_video

log = logging.getLogger("uvicorn.error")
MB = 1024 * 1024
DRAIN_LIMIT = 100 * MB  # body lớn hơn mức này thì từ chối ngay, không đọc
RESULT_DIR = Path(tempfile.gettempdir()) / "yolo-results"
video_slot = threading.Semaphore(1)  # mỗi lúc chỉ xử lý một video


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Nạp mô hình MỘT lần khi khởi động; mọi request dùng chung app.state.detector.
    start = time.perf_counter()
    app.state.detector = Detector(config.MODEL_PATH, config.MODEL_THREADS)
    RESULT_DIR.mkdir(exist_ok=True)
    log.info("Da nap mo hinh %s sau %.2fs", config.MODEL_NAME, time.perf_counter() - start)
    yield


app = FastAPI(title="YOLO Web API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def guard_and_log(request: Request, call_next):
    """Chặn body quá lớn trước khi lưu vào bộ nhớ hay ổ đĩa, và ghi log kèm X-Request-ID để lần theo request."""
    raw_id = request.headers.get("x-request-id", "")
    request_id = raw_id if re.fullmatch(r"[\w-]{1,64}", raw_id) else uuid.uuid4().hex[:12]
    start = time.perf_counter()
    limit = max(config.MAX_IMAGE_MB, config.MAX_VIDEO_MB) * MB + MB  # +1 MB cho phần multipart
    length = request.headers.get("content-length", "")
    if request.method == "POST" and not length.isdigit():
        response = JSONResponse({"detail": "Thiếu header Content-Length."}, 411)
    elif request.method == "POST" and int(length) > limit:
        # Đọc bỏ phần body (không lưu lại) rồi mới trả lời. Nếu trả lời khi body chưa nhận hết,
        # proxy trên cloud có thể kẹt ở việc gửi tiếp và client không nhận được mã 413.
        if int(length) <= DRAIN_LIMIT:
            async for _ in request.stream():
                pass
        response = JSONResponse({"detail": "File vượt giới hạn kích thước."}, 413)
    else:
        response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    log.info("rid=%s %s %s -> %s (%.0f ms, body %s B)", request_id, request.method,
             request.url.path, response.status_code,
             (time.perf_counter() - start) * 1000, length or 0)
    return response


# Thêm sau cùng để nằm NGOÀI cùng: cả phản hồi lỗi 413 cũng có header CORS.
if config.ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.ALLOWED_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )


@app.get("/health")
async def health():
    return {"status": "ok", "model": config.MODEL_NAME}


@app.get("/api/config")
async def get_config():
    """Giới hạn hiện hành, để frontend kiểm tra file trước khi gửi."""
    return {
        "model": config.MODEL_NAME,
        "default_conf": config.DEFAULT_CONF,
        "max_image_mb": config.MAX_IMAGE_MB,
        "max_video_mb": config.MAX_VIDEO_MB,
        "max_video_seconds": config.MAX_VIDEO_SECONDS,
    }


def read_upload(file: UploadFile, extensions: set[str], max_mb: float) -> bytes:
    if Path(file.filename or "").suffix.lower() not in extensions:
        raise HTTPException(415, f"Chỉ nhận định dạng: {', '.join(sorted(extensions))}.")
    if (file.size or 0) > max_mb * MB:
        raise HTTPException(413, f"File vượt giới hạn {max_mb:g} MB.")
    data = file.file.read()
    if not data:
        raise HTTPException(400, "File rỗng.")
    return data


# Endpoint khai báo bằng "def" (không phải "async def") nên FastAPI chạy trong thread riêng:
# YOLO tính toán nặng cũng không chặn /health.
@app.post("/api/detect/image")
def detect_image(
    request: Request,
    file: UploadFile = File(description="Ảnh JPG, JPEG hoặc PNG"),
    conf: float = Form(config.DEFAULT_CONF, ge=0.01, le=1),
):
    data = read_upload(file, {".jpg", ".jpeg", ".png"}, config.MAX_IMAGE_MB)
    # Không tin đuôi file: kiểm tra nội dung thật.
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as header:
            pixels = header.width * header.height
    except UnidentifiedImageError:
        raise HTTPException(415, "Nội dung file không phải ảnh JPG/PNG.")
    except Exception:
        raise HTTPException(400, "Ảnh bị hỏng, không đọc được.")
    if pixels > config.MAX_IMAGE_PIXELS:
        raise HTTPException(422, f"Ảnh quá lớn, tối đa {config.MAX_IMAGE_PIXELS // 10**6} megapixel.")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Ảnh bị hỏng, không giải mã được.")

    start = time.perf_counter()
    detections = request.app.state.detector.detect(image, conf, config.IMAGE_SIZE)
    elapsed = (time.perf_counter() - start) * 1000
    height, width = image.shape[:2]
    _, jpeg = cv2.imencode(".jpg", draw(image, detections), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return {
        "filename": file.filename,
        "width": width,
        "height": height,
        "conf": conf,
        "count": len(detections),
        "summary": dict(Counter(d["label"] for d in detections)),
        "detections": detections,
        "processing_ms": round(elapsed, 1),
        "image": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode(),
    }


@app.post("/api/detect/video")
def detect_video(
    request: Request,
    file: UploadFile = File(description="Video MP4 ngắn"),
    conf: float = Form(config.DEFAULT_CONF, ge=0.01, le=1),
):
    data = read_upload(file, {".mp4"}, config.MAX_VIDEO_MB)
    if data[4:8] != b"ftyp":  # chữ ký của họ file MP4
        raise HTTPException(415, "Nội dung file không phải video MP4.")
    if not video_slot.acquire(blocking=False):
        raise HTTPException(503, "Đang xử lý một video khác, thử lại sau.", {"Retry-After": "30"})
    try:
        delete_old_results()
        result_id = uuid.uuid4().hex
        output = RESULT_DIR / f"{result_id}.mp4"
        start = time.perf_counter()
        # File đầu vào tự xóa khi ra khỏi khối with, kể cả khi có lỗi.
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.mp4"
            source.write_bytes(data)
            del data
            try:
                result = process_video(source, output, request.app.state.detector, conf)
            except VideoRejected as exc:
                output.unlink(missing_ok=True)
                raise HTTPException(exc.status, exc.message)
            except Exception:
                output.unlink(missing_ok=True)
                raise
    finally:
        video_slot.release()
    return {
        "filename": file.filename,
        "conf": conf,
        **result,
        "processing_ms": round((time.perf_counter() - start) * 1000, 1),
        "video_url": f"/api/results/{result_id}.mp4",
        "expires_in_s": config.RESULT_TTL_SECONDS,
    }


@app.get("/api/results/{result_id}.mp4")
def get_result(result_id: str):
    path = RESULT_DIR / f"{result_id}.mp4"
    # Chỉ nhận đúng dạng id do server sinh ra, tránh đọc file tùy ý (path traversal).
    if not re.fullmatch(r"[0-9a-f]{32}", result_id) or not path.exists():
        raise HTTPException(404, "Kết quả không tồn tại hoặc đã hết hạn.")
    return FileResponse(path, media_type="video/mp4")


def delete_old_results():
    for path in RESULT_DIR.glob("*.mp4"):
        if time.time() - path.stat().st_mtime > config.RESULT_TTL_SECONDS:
            path.unlink(missing_ok=True)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    # Chi tiết lỗi nằm trong log; không trả stack trace cho người dùng.
    return JSONResponse({"detail": "Lỗi máy chủ, vui lòng thử lại."}, 500)
