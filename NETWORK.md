# Phân tích mạng

Mỗi câu gồm lệnh đã chạy, bằng chứng (output hoặc ảnh) và câu trả lời của nhóm. Ảnh để trong `network/images/`.

## Tuần 1

### Câu 1. HTTP request upload ảnh

```bash
curl -v -F "file=@<MSSV>_test.jpg" http://localhost:8000/api/detect/image -o ketqua.json
ss -ltnp | grep 8000
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Dòng request: <điền>
- Content-Type, vì sao là multipart/form-data, boundary để làm gì: <điền>
- Content-Length và mã trạng thái: <điền>
- Backend lắng nghe ở IP và cổng nào: <điền>

### Câu 2. Origin và CORS

```bash
ALLOWED_ORIGINS="" uvicorn app.main:app --port 8000   # tạm tắt CORS, rồi tải lại http://localhost:5173
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Vì sao là hai origin khác nhau: <điền>
- Ảnh lỗi trong DevTools (Console và Network): <điền>
- Vì sao server trả 200 mà trình duyệt vẫn báo lỗi: <điền>
- GET /api/config và POST /api/detect/image bị chặn khác nhau thế nào: <điền>

### Câu 3. File không hợp lệ

```bash
echo "xin chao" > gia.jpg
head -c 12000000 /dev/zero > to.jpg
curl -i -F "file=@gia.jpg" http://localhost:8000/api/detect/image
curl -i -F "file=@to.jpg" http://localhost:8000/api/detect/image
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Mã trả về cho từng file: <điền>
- Vì sao chọn mã đó: <điền>

### Câu 4. Thời gian upload và thời gian xử lý

```bash
# Lấy processing_ms trong response
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Phép tính cho 10 Mb/s và 100 Mb/s: <điền>
- Thời gian YOLO đo được: <điền>
- Phần nào chiếm nhiều thời gian hơn: <điền>

## Tuần 2

### Câu 1. Mạng Docker

```bash
docker network ls
docker network inspect <tên project>_appnet
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Subnet, gateway, IP từng container: <điền>
- Thuộc dải private nào: <điền>
- Vì sao hai máy có container trùng IP mà không xung đột: <điền>

### Câu 2. DNS theo tên service

```bash
docker compose exec frontend getent hosts backend
docker compose exec frontend cat /etc/resolv.conf
docker compose exec frontend wget -qO- http://localhost:8000/health
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- backend phân giải thành IP nào, bởi DNS server nào: <điền>
- Vì sao localhost:8000 thất bại: <điền>

### Câu 3. React chạy ở đâu và vai trò của nginx

```bash
# Ảnh DevTools > Network khi dùng http://localhost:8080
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- React chạy ở đâu: <điền>
- Vì sao cần nginx chuyển tiếp /api/: <điền>
- Vì sao hết lỗi CORS: <điền>

### Câu 4. DNAT và địa chỉ lắng nghe

```bash
docker compose ps
sudo iptables -t nat -L -n
BACKEND_HOST=127.0.0.1 docker compose up -d
docker compose ps
curl -i http://localhost:8080/api/config
docker compose exec backend ss -ltnp
docker compose up -d      # trả lại như cũ
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Luật DNAT của cổng 8080, so với bảng NAT/PAT trong bài giảng: <điền>
- Health check khi backend nghe 127.0.0.1: <điền>
- Request qua nginx khi đó và giải thích bằng ss: <điền>

### Câu 5. Bắt gói trên bridge

```bash
NET=$(docker network ls -q -f name=appnet)
sudo tcpdump -i br-$NET -w week2.pcapng
# Lọc trong Wireshark: tcp.port == 8000 || arp
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Truy vấn DNS cho tên backend (có hay không, vì sao): <điền>
- Bắt tay TCP giữa nginx và backend (số thứ tự gói): <điền>
- HTTP POST chứa ảnh và response JSON (số thứ tự gói): <điền>

## Tuần 3

### Câu 1. DNS công khai

```bash
dig <frontend>.onrender.com
dig <backend>.onrender.com
dig -x <IP trả về>
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Loại bản ghi, TTL: <điền>
- IP của container hay của proxy, dựa vào đâu: <điền>

### Câu 2. TLS

```bash
curl -v https://<backend>.onrender.com/health
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Phiên bản TLS, bộ mã: <điền>
- Tổ chức cấp và thời hạn chứng chỉ: <điền>
- ALPN: <điền>
- Số RTT trước byte HTTP đầu tiên: <điền>

### Câu 3. CORS trên cloud

```bash
# DevTools > Network, bật cột Method, tìm request OPTIONS
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Vì sao trên cloud lại cần CORS: <điền>
- Ảnh preflight OPTIONS và header Access-Control-*: <điền>

### Câu 4. Khởi động nguội

```bash
curl -o /dev/null -s -w "%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}\n" https://<backend>.onrender.com/health
# Chạy lần 1 sau khi để yên hơn 15 phút, lần 2 ngay sau đó
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Bảng tách DNS, TCP, TLS, chờ server cho hai lần đo: <điền>
- Khởi động nguội làm chậm giai đoạn nào: <điền>

### Câu 5. Vượt giới hạn trên cloud

```bash
curl -i -F "file=@video_25MB.mp4" https://<backend>.onrender.com/api/detect/video
curl -i -F "file=@video_dai.mp4" https://<backend>.onrender.com/api/detect/video
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Mã trạng thái từng trường hợp: <điền>
- Do FastAPI hay proxy trả về, bằng chứng từ header, nội dung lỗi, log backend: <điền>

### Câu 6. Bắt gói bản cloud

```bash
sudo tcpdump -i any -w week3.pcapng "port 53 or port 443"
# Lọc trong Wireshark: dns || tls.handshake.type == 1 || tls.handshake.type == 2
```

**Bằng chứng**

<dán output hoặc ảnh>

**Trả lời**

- Truy vấn DNS, bắt tay TCP (số thứ tự gói): <điền>
- ClientHello với SNI, ServerHello (số thứ tự gói): <điền>
- So với week2.pcapng, người nghe lén còn thấy gì: <điền>
