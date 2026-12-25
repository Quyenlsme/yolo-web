# Ứng dụng web phát hiện đối tượng bằng YOLO

Mini project học phần Mạng máy tính. Người dùng upload một ảnh hoặc video MP4 ngắn, backend chạy YOLO rồi trả về ảnh/video đã vẽ khung, nhãn và độ tin cậy.

- Frontend: `<URL frontend>`
- Health check backend: `<URL backend>/health`

| Thành viên | MSSV | Phần việc |
|---|---|---|
| <họ tên> | <MSSV> | <phần việc> |

![Ảnh chụp màn hình](<đường dẫn ảnh>)

## Kiến trúc

Bản cloud (Render):

```mermaid
flowchart LR
  U[Trình duyệt]
  DNS[DNS công khai]
  GH[GitHub]
  subgraph R[Render]
    S[Static site: React đã build]
    P[Proxy của nền tảng: kết thúc TLS]
    B[Backend FastAPI, 0.0.0.0:PORT]
    Y[YOLO ONNX, nạp một lần]
  end
  U -- "DNS, UDP 53 (hoặc DoH, TCP 443)" --> DNS
  U -- "HTTPS, TCP 443: HTML, JS, CSS" --> S
  U -- "HTTPS, TCP 443: /api, /health" --> P
  P -- "HTTP, TCP PORT (mặc định 10000)" --> B
  B -- "gọi hàm, cùng tiến trình" --> Y
  GH -- "HTTPS, TCP 443: deploy khi push main" --> R
```

Bản Docker Compose trên máy:

```mermaid
flowchart LR
  U[Trình duyệt] -- "HTTP, TCP 8080" --> H[Máy host, DNAT 8080 sang 80]
  subgraph N[Mạng bridge appnet]
    F[frontend: nginx, cổng 80]
    B[backend: FastAPI + YOLO, cổng 8000]
  end
  H -- "HTTP, TCP 80" --> F
  F -- "HTTP, TCP 8000: /api/ tới http://backend:8000" --> B
```

Mô hình `yolo26n` của Ultralytics đã huấn luyện sẵn (80 lớp COCO), được export sang ONNX lúc build image. Image chạy thật chỉ cần ONNX Runtime, không cần PyTorch, nên vừa bộ nhớ 512 MB của gói miễn phí.

## Chạy bằng Docker

Cần Docker và Docker Compose. Lần build đầu tải PyTorch để export mô hình nên mất vài phút.

```bash
git clone <URL repo> && cd <tên repo>
cp .env.example .env
docker compose up --build        # mở http://localhost:8080
```

| Việc | Lệnh |
|---|---|
| Chạy nền | `docker compose up --build -d` |
| Trạng thái | `docker compose ps` |
| Xem log | `docker compose logs -f backend` |
| Dừng | `docker compose down` |
| Dọn image của project | `docker compose down --rmi local` |

## Chạy cục bộ không dùng Docker

Cần Python 3.12 và Node.js 22.

```bash
# Terminal 1: backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -r requirements-export.txt
python scripts/export_model.py yolo26n models    # chỉ cần chạy một lần
uvicorn app.main:app --port 8000                 # tài liệu API: http://localhost:8000/docs

# Terminal 2: frontend
cd frontend
npm ci
npm run dev                                      # mở http://localhost:5173
```

Chạy test: `cd backend && pytest -v`

## API

| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/health` | Trạng thái dịch vụ |
| GET | `/api/config` | Giới hạn và ngưỡng mặc định |
| POST | `/api/detect/image` | Form `file` (JPG, JPEG, PNG), `conf` (0.01 đến 1). Trả JSON kèm ảnh đã vẽ khung dạng base64 |
| POST | `/api/detect/video` | Form `file` (MP4), `conf`. Trả JSON có bảng đếm và `video_url` |
| GET | `/api/results/{id}.mp4` | Tải video kết quả, giữ 10 phút |

| Mã lỗi | Khi nào |
|---|---|
| 400 | File rỗng hoặc hỏng |
| 411 | Request không có `Content-Length` |
| 413 | File vượt giới hạn dung lượng |
| 415 | Sai định dạng, kể cả file đổi đuôi |
| 422 | Sai tham số, hoặc video quá dài, ảnh/video quá nhiều điểm ảnh |
| 503 | Đang xử lý một video khác |

## Biến môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MODEL_NAME` | `yolo26n` | Mô hình, chọn lúc build image |
| `MAX_IMAGE_MB`, `MAX_VIDEO_MB` | 10, 20 | Giới hạn dung lượng |
| `MAX_VIDEO_SECONDS` | 10 | Giới hạn thời lượng video |
| `DEFAULT_CONF` | 0.25 | Ngưỡng độ tin cậy mặc định |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Các origin được phép (CORS), cách nhau bằng dấu phẩy |
| `HOST`, `PORT` | `0.0.0.0`, 8000 | Địa chỉ và cổng lắng nghe. Render tự đặt `PORT` |
| `VITE_API_BASE_URL` | rỗng | URL backend, đặt khi build frontend trên cloud |

## Triển khai lên Render

1. **Backend**: New > Web Service, chọn repo. Language `Docker`, Branch `main`, Root Directory `backend`, Instance Type `Free`, Health Check Path `/health`, Auto-Deploy bật. Biến môi trường: `MAX_VIDEO_SECONDS=5`, `ALLOWED_ORIGINS` điền ở bước 3.
2. **Frontend**: New > Static Site, cùng repo. Root Directory `frontend`, Build Command `npm ci && npm run build`, Publish Directory `dist`, biến `VITE_API_BASE_URL=https://<backend>.onrender.com`.
3. Quay lại backend, đặt `ALLOWED_ORIGINS=https://<frontend>.onrender.com` (không có dấu `/` ở cuối) rồi deploy lại.

Ứng dụng này không dùng secret nào. Nếu sau này có, đặt trong mục Environment của backend. Không đặt vào biến `VITE_*`, vì các biến này nằm trong mã JavaScript gửi tới trình duyệt.

**Quay lại phiên bản cũ:** trên dashboard, mở service, chọn bản deploy chạy tốt gần nhất và bấm Rollback. Rollback chỉ đổi bản đang chạy, nên cần sửa lỗi trong mã bằng `git revert <commit>` rồi push lên `main`.

## Giới hạn

- Gói miễn phí: 512 MB RAM, 0,1 CPU, ngủ sau 15 phút không có request, thức dậy mất khoảng 1 phút.
- Ổ đĩa tạm: video kết quả mất khi service khởi động lại hoặc ngủ.
- Video được thu về cạnh dài 640 px và nhận diện ở cỡ 320 để chạy kịp trên CPU, nên dễ bỏ sót vật nhỏ. Mỗi lúc chỉ xử lý một video.
- Bảng đếm của video tính số lượt phát hiện theo khung hình, không phải số vật thể khác nhau.
- Kết quả của mô hình không chắc chắn, có thể nhầm hoặc bỏ sót.
- Số đo thực tế của nhóm trên cloud: <thời gian upload, thời gian xử lý ảnh, thời gian xử lý video, RAM>

## Hướng cải tiến

- <điền hướng cải tiến của nhóm>

## Sử dụng AI

Bộ khung mã nguồn và bản nháp tài liệu được tạo với sự hỗ trợ của Claude (Anthropic). Phần nhóm tự làm, tự sửa: <mô tả cụ thể>. Ảnh, output lệnh và file bắt gói trong `NETWORK.md` là do nhóm tự đo.

## Tự đánh giá cá nhân

### <Họ tên, MSSV>

<Khoảng nửa trang: đã làm gì, học được gì>
