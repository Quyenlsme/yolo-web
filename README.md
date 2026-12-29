# Ứng dụng web phát hiện đối tượng bằng YOLO

Mini project học phần Mạng máy tính. Người dùng upload một ảnh hoặc video MP4 ngắn, backend chạy YOLO rồi trả về ảnh/video đã vẽ khung, nhãn và độ tin cậy.

- Ứng dụng: https://yolo-20203758-web.onrender.com
- Health check backend: https://yolo-20203758.onrender.com/health
- Phân tích mạng: [NETWORK.md](NETWORK.md)

Dịch vụ miễn phí ngủ khi không dùng, lần mở đầu có thể phải chờ khoảng 20 giây đến 1 phút.

| Thành viên | MSSV | Phần việc |
|---|---|---|
| Phạm Lê Quyền | 20203758 | Toàn bộ project (làm cá nhân) |

![Ứng dụng chạy trên cloud](network/images/cloud-anh.png)

## Kiến trúc

Bản cloud (Render):

```mermaid
flowchart LR
  U[Trình duyệt]
  DNS[DNS công khai]
  GH[GitHub, nhánh main]
  P["Proxy Cloudflare và Render<br/>216.24.57.16, 216.24.57.18<br/>kết thúc TLS"]
  subgraph R[Render]
    S[Static site: React đã build]
    B["Container backend, Singapore<br/>uvicorn + FastAPI, 0.0.0.0:PORT"]
    Y[YOLO ONNX, nạp một lần]
  end
  U -- "DNS, UDP 53" --> DNS
  U -- "HTTPS, TCP 443: trang web và /api" --> P
  P -- "yolo-20203758-web" --> S
  P -- "yolo-20203758: HTTP, TCP PORT" --> B
  B -- "gọi hàm, cùng tiến trình" --> Y
  GH -- "HTTPS, TCP 443: tự deploy khi push" --> R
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
git clone https://github.com/Quyenlsme/yolo-web && cd yolo-web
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

Thu lại bằng chứng mạng: `scripts/tuan2.sh` (Docker), `scripts/tuan3.sh` và `scripts/tuan3b.sh` (cloud).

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
2. **Frontend**: New > Static Site, cùng repo. Root Directory `frontend`, Build Command `npm ci && npm run build`, Publish Directory `dist`, biến `VITE_API_BASE_URL=https://yolo-20203758.onrender.com`.
3. Quay lại backend, đặt `ALLOWED_ORIGINS=https://yolo-20203758-web.onrender.com` (không có dấu `/` ở cuối) rồi deploy lại.

Ứng dụng này không dùng secret nào. Nếu sau này có, đặt trong mục Environment của backend. Không đặt vào biến `VITE_*`, vì các biến này nằm trong mã JavaScript gửi tới trình duyệt.

Render tự deploy khi có commit mới trên `main`. Mỗi service chỉ deploy khi file trong Root Directory của nó thay đổi.

![Render tự deploy khi có commit mới](network/images/render-autodeploy.png)

**Quay lại phiên bản cũ:** trên dashboard, mở service, chọn bản deploy chạy tốt gần nhất và bấm Rollback. Rollback chỉ đổi bản đang chạy, nên cần sửa lỗi trong mã bằng `git revert <commit>` rồi push lên `main`.

## Giới hạn

- Gói miễn phí: 512 MB RAM, 0,1 CPU, ngủ sau 15 phút không có request, thức dậy mất khoảng 1 phút.
- Ổ đĩa tạm: video kết quả mất khi service khởi động lại hoặc ngủ.
- Video được thu về cạnh dài 640 px và nhận diện ở cỡ 320 để chạy kịp trên CPU, nên dễ bỏ sót vật nhỏ. Mỗi lúc chỉ xử lý một video.
- Bảng đếm của video tính số lượt phát hiện theo khung hình, không phải số vật thể khác nhau.
- Kết quả của mô hình không chắc chắn, có thể nhầm hoặc bỏ sót.
- Mô hình nano bỏ sót người bị che: trong ảnh ở đầu trang, hai người đi sát nhau chỉ được nhận là một `person`.

Số đo thực tế:

| Trường hợp | Upload | YOLO xử lý | Tổng |
|---|---|---|---|
| Cloud, ảnh 4000 × 6000, 1,9 MB | 0,41 s | 0,49 s | 2,95 s |
| Cloud, video 4 s, 60 khung hình | 0,61 s | 12,14 s | 13,23 s |
| Cloud, `/health` khi dịch vụ đang ngủ | | | 17,53 s |
| Cloud, `/health` khi dịch vụ đang chạy | | | 0,19 đến 0,21 s |
| Máy cá nhân, cùng ảnh 4000 × 6000 | | 0,09 s | |

RAM của container backend trên máy cá nhân: khoảng 113 MB.

## Hướng cải tiến

- Thu nhỏ ảnh ở trình duyệt trước khi upload. YOLO chỉ dùng ảnh cạnh dài 640 px, nên gửi ảnh 24 megapixel là lãng phí cả đường truyền lẫn CPU.
- Trả ảnh kết quả qua URL thay vì base64 trong JSON, vì base64 làm dữ liệu tăng khoảng 33%.
- Xử lý video qua hàng đợi và báo tiến độ, để trình duyệt không phải giữ một request dài.

## Sử dụng AI

Project dùng Claude (Anthropic) với mức độ như sau:

- **AI viết:** mã nguồn backend, frontend, test, Dockerfile, Compose, các script trong `scripts/`, bản nháp README và bản nháp câu trả lời trong `NETWORK.md` dựa trên số liệu đo được. AI cũng hướng dẫn từng bước cài đặt và triển khai.
- **Tự thực hiện:** cài môi trường, build và chạy ứng dụng, chạy các lệnh đo, tạo lỗi CORS và chụp DevTools, bắt gói bằng tcpdump, tạo repo GitHub, triển khai và cấu hình trên Render, đọc lại và kiểm tra nội dung. Toàn bộ ảnh chụp, output và file pcapng được đo trên máy và dịch vụ của tôi.

## Tự đánh giá cá nhân

### Phạm Lê Quyền, 20203758

Em làm project này một mình. Phần mã nguồn chủ yếu do AI viết, còn em cài môi trường trên Ubuntu, chạy ứng dụng, đo, bắt gói và đưa hai dịch vụ lên Render.

Đo và bắt gói bản cloud là phần mất nhiều thời gian nhất. Mỗi lần đo khởi động nguội, em phải để dịch vụ nghỉ hơn 15 phút cho nó ngủ hẳn. Có lần DNS không phân giải được tên miền nên lần đo đó phải bỏ, và việc đo kéo sang hôm sau. Lúc chạy bằng Docker, file bắt gói cũng không được tạo trong lần đầu và em phải chạy lại tcpdump bằng tay.

Lỗi khó hiểu nhất là khi gửi file 23 MB lên cloud. Trên máy, file quá lớn vẫn nhận mã 413, còn trên cloud thì chờ hết 60 giây không có phản hồi. Khác biệt nằm ở proxy đứng giữa. Sau khi sửa backend để đọc hết body rồi mới trả lời, em đo lại và nhận được 413 sau 10,13 giây.

Về mạng, em hiểu rõ hơn hai điều. Khi có lỗi CORS, server vẫn có thể đã trả 200, và chính trình duyệt là bên chặn. Container báo healthy cũng chưa chắc container khác gọi được, vì health check chạy bên trong container đó.

Phần em cần tìm hiểu thêm là bên trong mô hình YOLO, nhất là bước lọc các khung trùng nhau (NMS). Project này tập trung vào đường đi của request nên em chưa đi sâu vào phần đó.
