import subprocess

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from imageio_ffmpeg import get_ffmpeg_exe

from app import config
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # "with" để chạy lifespan (nạp mô hình)
        yield c


@pytest.fixture(scope="module")
def jpg():
    image = np.full((240, 320, 3), 200, np.uint8)
    cv2.circle(image, (160, 120), 60, (0, 0, 255), -1)
    return cv2.imencode(".jpg", image)[1].tobytes()


def make_video(path, seconds):
    subprocess.run([get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"testsrc=duration={seconds}:size=320x240:rate=10", "-pix_fmt", "yuv420p",
                    str(path)], check=True)
    return path.read_bytes()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_valid_image(client, jpg):
    r = client.post("/api/detect/image", files={"file": ("a.jpg", jpg, "image/jpeg")})
    body = r.json()
    assert r.status_code == 200
    assert (body["width"], body["height"]) == (320, 240)
    assert body["count"] == len(body["detections"])
    assert body["processing_ms"] > 0
    assert body["image"].startswith("data:image/jpeg;base64,")


def test_text_renamed_to_jpg_is_415(client):
    r = client.post("/api/detect/image", files={"file": ("a.jpg", b"hello", "image/jpeg")})
    assert r.status_code == 415
    assert client.get("/health").status_code == 200  # server vẫn sống


def test_wrong_extension_is_415(client):
    r = client.post("/api/detect/image", files={"file": ("a.gif", b"GIF89a", "image/gif")})
    assert r.status_code == 415


def test_image_over_limit_is_413(client):
    big = b"\xff" * (int(config.MAX_IMAGE_MB * 1024 * 1024) + 1)
    r = client.post("/api/detect/image", files={"file": ("a.jpg", big, "image/jpeg")})
    assert r.status_code == 413


def test_body_over_global_limit_is_413(client):
    big = b"\x00" * (int(config.MAX_VIDEO_MB * 1024 * 1024) + 2 * 1024 * 1024)
    r = client.post("/api/detect/video", files={"file": ("a.mp4", big, "video/mp4")})
    assert r.status_code == 413
    assert "x-request-id" in r.headers


def test_bad_conf_is_422(client, jpg):
    r = client.post("/api/detect/image", files={"file": ("a.jpg", jpg)}, data={"conf": "2"})
    assert r.status_code == 422


def test_video_roundtrip(client, tmp_path):
    data = make_video(tmp_path / "in.mp4", 1)
    r = client.post("/api/detect/video", files={"file": ("a.mp4", data, "video/mp4")})
    body = r.json()
    assert r.status_code == 200
    assert body["frames"] == 10
    video = client.get(body["video_url"])
    assert video.status_code == 200
    assert video.content[4:8] == b"ftyp"


def test_video_too_long_is_422(client, tmp_path):
    data = make_video(tmp_path / "in.mp4", config.MAX_VIDEO_SECONDS + 2)
    r = client.post("/api/detect/video", files={"file": ("a.mp4", data, "video/mp4")})
    assert r.status_code == 422


def test_cors_only_allows_frontend(client):
    good = client.get("/health", headers={"Origin": config.ALLOWED_ORIGINS[0]})
    bad = client.get("/health", headers={"Origin": "https://evil.example"})
    assert good.headers["access-control-allow-origin"] == config.ALLOWED_ORIGINS[0]
    assert "access-control-allow-origin" not in bad.headers
