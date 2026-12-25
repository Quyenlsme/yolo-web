"""Xử lý video từng khung hình: đọc bằng OpenCV, vẽ khung, nén H.264 bằng ffmpeg."""
import subprocess
from collections import Counter
from pathlib import Path

import cv2
from imageio_ffmpeg import get_ffmpeg_exe

from . import config
from .detector import Detector, draw


class VideoRejected(Exception):
    """Video đọc được nhưng vượt giới hạn, hoặc không giải mã được."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def process_video(src: Path, dst: Path, detector: Detector, conf: float) -> dict:
    cap = cv2.VideoCapture(str(src))
    encoder = None
    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not cap.isOpened() or width <= 0 or height <= 0:
            raise VideoRejected(400, "Không giải mã được video, file có thể bị hỏng.")
        fps = cap.get(cv2.CAP_PROP_FPS)
        fps = fps if 1 <= fps <= 240 else 25.0
        if fps > config.MAX_VIDEO_FPS:
            raise VideoRejected(422, f"Video {fps:.0f} fps, giới hạn {config.MAX_VIDEO_FPS} fps.")
        if max(width, height) > config.MAX_VIDEO_WIDTH:
            raise VideoRejected(422, f"Video {width}x{height}, cạnh dài tối đa "
                                     f"{config.MAX_VIDEO_WIDTH} px.")
        too_long = f"Video dài hơn giới hạn {config.MAX_VIDEO_SECONDS:g} giây."
        max_frames = int(config.MAX_VIDEO_SECONDS * fps) + 2
        if cap.get(cv2.CAP_PROP_FRAME_COUNT) > max_frames:
            raise VideoRejected(422, too_long)

        frames = 0
        totals, frames_with, max_in_frame = Counter(), Counter(), Counter()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frames += 1
            if frames > max_frames:  # metadata có thể sai nên vẫn đếm lại
                raise VideoRejected(422, too_long)

            # Thu nhỏ trước khi vẽ; H.264 yuv420p cần chiều rộng/cao chẵn.
            h, w = frame.shape[:2]
            scale = min(1.0, config.OUTPUT_VIDEO_SIDE / max(h, w))
            size = (max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2))
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)

            detections = detector.detect(frame, conf, config.VIDEO_SIZE)
            in_frame = Counter(d["label"] for d in detections)
            totals.update(in_frame)
            frames_with.update(in_frame.keys())
            max_in_frame |= in_frame

            if encoder is None:
                encoder = _start_encoder(dst, size, fps)
            encoder.stdin.write(draw(frame, detections).tobytes())

        if encoder is None:
            raise VideoRejected(400, "Video không có khung hình nào đọc được.")
        encoder.stdin.close()
        if encoder.wait(timeout=120) != 0:
            raise RuntimeError("ffmpeg nen video that bai")
        return {
            "frames": frames,
            "fps": round(fps, 2),
            "duration_s": round(frames / fps, 2),
            "summary": [
                {"label": label, "max_in_frame": max_in_frame[label],
                 "frames_with": frames_with[label], "total_detections": total}
                for label, total in totals.most_common()
            ],
        }
    finally:
        cap.release()
        if encoder is not None and encoder.poll() is None:
            encoder.kill()
            encoder.wait()


def _start_encoder(dst: Path, size: tuple[int, int], fps: float) -> subprocess.Popen:
    # Trình duyệt chỉ phát chắc chắn H.264 + yuv420p; faststart để xem được khi chưa tải hết.
    return subprocess.Popen(
        [get_ffmpeg_exe(), "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-r", f"{fps:.5f}",
         "-i", "-", "-an", "-c:v", "libx264", "-preset", "ultrafast", "-threads", "1",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)],
        stdin=subprocess.PIPE,
    )
