"""Chạy mô hình YOLO (định dạng ONNX): tiền xử lý -> suy luận -> hậu xử lý -> vẽ khung."""
import ast
import threading
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

IOU_THRESHOLD = 0.45
STRIDE = 32


class Detector:
    def __init__(self, model_path: Path, threads: int = 1):
        if not Path(model_path).exists():
            raise RuntimeError(
                f"Khong thay mo hinh {model_path}. Hay chay: python scripts/export_model.py"
            )
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.enable_cpu_mem_arena = False  # chậm hơn chút nhưng tiết kiệm RAM
        self.session = ort.InferenceSession(
            str(model_path), options, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        meta = self.session.get_modelmeta().custom_metadata_map
        self.names: dict[int, str] = ast.literal_eval(meta["names"])
        self.lock = threading.Lock()  # mỗi lúc chỉ suy luận một ảnh, để RAM không tăng vọt

    def detect(self, image: np.ndarray, conf: float, size: int) -> list[dict]:
        h, w = image.shape[:2]
        # 1. Thu ảnh về cạnh dài = size, đệm viền xám cho chia hết 32 (letterbox).
        scale = size / max(h, w)
        new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
        pad_w, pad_h = -new_w % STRIDE, -new_h % STRIDE
        left, top = pad_w // 2, pad_h // 2
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        padded = cv2.copyMakeBorder(
            resized, top, pad_h - top, left, pad_w - left,
            cv2.BORDER_CONSTANT, value=(114, 114, 114),
        )
        # 2. BGR -> RGB, HWC -> NCHW, 0..255 -> 0..1.
        blob = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None]
        blob = blob.astype(np.float32) / 255.0

        # 3. Suy luận. Đầu ra (1, 4 + số_lớp, số_ứng_viên).
        with self.lock:
            output = self.session.run(None, {self.input_name: blob})[0][0].T

        # 4. Lọc theo độ tin cậy, bỏ khung trùng nhau (NMS) theo từng lớp.
        scores_all = output[:, 4:]
        class_ids = scores_all.argmax(1)
        scores = scores_all[np.arange(len(output)), class_ids]
        keep = scores >= conf
        boxes, scores, class_ids = output[keep, :4], scores[keep], class_ids[keep]
        if len(boxes) == 0:
            return []
        xywh = np.column_stack([boxes[:, 0] - boxes[:, 2] / 2,
                                boxes[:, 1] - boxes[:, 3] / 2, boxes[:, 2:]])
        picked = cv2.dnn.NMSBoxesBatched(
            xywh.tolist(), scores.tolist(), class_ids.tolist(), conf, IOU_THRESHOLD
        )

        # 5. Đổi toạ độ về ảnh gốc.
        detections = []
        for i in np.array(picked).flatten():
            x, y, bw, bh = xywh[i]
            detections.append({
                "class_id": int(class_ids[i]),
                "label": self.names[int(class_ids[i])],
                "confidence": round(float(scores[i]), 4),
                "box": {
                    "x1": round(float(np.clip((x - left) / scale, 0, w)), 1),
                    "y1": round(float(np.clip((y - top) / scale, 0, h)), 1),
                    "x2": round(float(np.clip((x + bw - left) / scale, 0, w)), 1),
                    "y2": round(float(np.clip((y + bh - top) / scale, 0, h)), 1),
                },
            })
        return sorted(detections, key=lambda d: -d["confidence"])


def draw(image: np.ndarray, detections: list[dict]) -> np.ndarray:
    """Vẽ khung và nhãn trực tiếp lên ảnh."""
    unit = max(image.shape[:2]) / 640
    thick = max(1, round(2 * unit))
    font_scale = max(0.4, 0.5 * unit)
    for d in detections:
        hue = d["class_id"] * 47 % 180
        color = cv2.cvtColor(np.uint8([[[hue, 200, 200]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
        x1, y1, x2, y2 = (int(d["box"][k]) for k in ("x1", "y1", "x2", "y2"))
        cv2.rectangle(image, (x1, y1), (x2, y2), color, thick)
        text = f'{d["label"]} {d["confidence"]:.2f}'
        (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thick)
        ty = max(y1, th + base)
        cv2.rectangle(image, (x1, ty - th - base), (x1 + tw, ty), color, -1)
        cv2.putText(image, text, (x1, ty - base // 2), cv2.FONT_HERSHEY_SIMPLEX,
                    font_scale, (255, 255, 255), max(1, thick // 2), cv2.LINE_AA)
    return image
