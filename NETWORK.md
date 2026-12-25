# Phân tích mạng

Mỗi câu gồm lệnh đã chạy, bằng chứng (output hoặc ảnh) và câu trả lời của nhóm. Ảnh để trong `network/images/`.

## Tuần 1

Môi trường đo: Ubuntu, backend chạy trực tiếp bằng uvicorn ở cổng 8000, frontend chạy bằng Vite ở cổng 5173.

### Câu 1. HTTP request upload ảnh

```bash
curl -sv -F "file=@20203758_test.jpg" http://localhost:8000/api/detect/image -o ketqua.json
ss -ltnp | grep 8000
```

**Bằng chứng**

```text
* IPv6: ::1
* IPv4: 127.0.0.1
*   Trying [::1]:8000...
* connect to ::1 port 8000 from ::1 port 37022 failed: Kết nối bị từ chối
*   Trying 127.0.0.1:8000...
* Established connection to localhost (127.0.0.1 port 8000) from 127.0.0.1 port 39998
> POST /api/detect/image HTTP/1.1
> Host: localhost:8000
> User-Agent: curl/8.18.0
> Accept: */*
> Content-Length: 1910721
> Content-Type: multipart/form-data; boundary=------------------------wh4VXiSw9PDE3wf6blwrjO
> Expect: 100-continue
< HTTP/1.1 100 Continue
* upload completely sent off: 1910721 bytes
< HTTP/1.1 200 OK
< server: uvicorn
< content-length: 4397295
< content-type: application/json

LISTEN 0  2048  127.0.0.1:8000  0.0.0.0:*  users:(("uvicorn",pid=10669,fd=15))
```

**Trả lời**

- **Dòng request:** `POST /api/detect/image HTTP/1.1`, gồm phương thức, đường dẫn và phiên bản giao thức.
- **Content-Type:** `multipart/form-data`, vì body có thể chở nhiều phần: file ảnh nhị phân và các trường văn bản như `conf`. Boundary là chuỗi đánh dấu chỗ bắt đầu và kết thúc của từng phần, nhờ đó server tách được file ra khỏi body.
- **Content-Length:** 1 910 721 byte. Số này lớn hơn dung lượng ảnh một chút vì tính cả boundary và header của từng phần. Có thể thấy rõ ở câu 3: file đúng 12 000 000 byte tạo ra body 12 000 196 byte.
- **Mã trạng thái:** `200 OK`. Mã `100 Continue` đứng trước là do body lớn: curl gửi header trước, chờ server đồng ý rồi mới gửi ảnh.
- **Địa chỉ lắng nghe:** `127.0.0.1:8000`, tức chỉ loopback IPv4, nên máy khác trong mạng không gọi được. curl thử IPv6 `::1` trước và bị từ chối cũng vì lý do này. Phía client dùng cổng tạm 39998.

### Câu 2. Origin và CORS

```bash
ALLOWED_ORIGINS="" uvicorn app.main:app --port 8000   # tạm tắt CORS, rồi tải lại http://localhost:5173
```

**Bằng chứng**

![Lỗi CORS trong Console](network/images/cors-console.png)

![Lỗi CORS trong tab Network](network/images/cors-network.png)

Log của backend cùng lúc đó:

```text
rid=f9254bdb2a71 GET /api/config -> 200 (1 ms, body 0 B)
rid=e7cd68b57524 OPTIONS /api/detect/image -> 405 (1 ms, body 0 B)
```

**Trả lời**

- **Vì sao là hai origin:** origin gồm giao thức, tên máy và cổng. Hai địa chỉ cùng `http` và `localhost` nhưng khác cổng (5173 và 8000), nên là hai origin khác nhau.
- **Vì sao server trả 200 mà trình duyệt vẫn báo lỗi:** CORS do trình duyệt thực thi. Với `GET /api/config`, request vẫn tới server và được trả 200, nhưng response thiếu header `Access-Control-Allow-Origin`, nên trình duyệt không cho JavaScript đọc. curl không áp dụng CORS nên không gặp lỗi này.
- **Vì sao POST bị chặn theo cách khác:** frontend gửi thêm header `X-Request-ID`, nên trình duyệt phải hỏi trước bằng request preflight `OPTIONS`. Khi tắt CORS, server trả 405 cho `OPTIONS`. Log không có dòng `POST` nào, tức là ảnh chưa hề được gửi.

### Câu 3. File không hợp lệ

```bash
echo "xin chao" > gia.jpg
head -c 12000000 /dev/zero > to.jpg
curl -si -F "file=@gia.jpg" http://localhost:8000/api/detect/image
curl -si -F "file=@to.jpg" http://localhost:8000/api/detect/image
```

**Bằng chứng**

```text
HTTP/1.1 415 Unsupported Media Type
{"detail":"Nội dung file không phải ảnh JPG/PNG."}

HTTP/1.1 413 Request Entity Too Large
{"detail":"File vượt giới hạn 10 MB."}
```

![Thông báo lỗi 415 trên giao diện](network/images/loi-415.png)

**Trả lời**

- **File văn bản đổi đuôi thành `.jpg`: 415.** Backend kiểm tra nội dung thật thay vì tin đuôi file. Nội dung không thuộc kiểu được hỗ trợ, đúng nghĩa Unsupported Media Type.
- **File 12 MB: 413.** Vấn đề nằm ở dung lượng, vượt giới hạn 10 MB, nên dùng mã dành riêng cho body quá lớn.
- **Không dùng 400** cho hai trường hợp này vì 415 và 413 nói rõ nguyên nhân hơn. Ứng dụng dành 400 cho file rỗng hoặc ảnh bị hỏng. Sau cả hai lỗi, server vẫn xử lý request tiếp theo bình thường.

### Câu 4. Thời gian upload và thời gian xử lý

**Bằng chứng**

```text
rid=41b92d365878 POST /api/detect/video -> 200 (11771 ms, body 5884304 B)
Ảnh 4000x6000: processing_ms = 91.1 ms, 4 đối tượng
```

![Kết quả xử lý video](network/images/ket-qua-video.png)

**Trả lời**

Thời gian upload = dung lượng (bit) / tốc độ đường lên, bỏ qua trễ lan truyền và phần header:

| File | Dung lượng | Đường lên 10 Mb/s | Đường lên 100 Mb/s |
|---|---|---|---|
| Video theo đề | 20 MB = 160 Mb | 16 s | 1,6 s |
| Video đã đo | 5,88 MB = 47,1 Mb | 4,7 s | 0,47 s |

- Với video đã đo, server mất khoảng 11,8 s cho cả request. Đây là số đo trên localhost nên thời gian truyền gần như bằng 0, phần lớn là YOLO xử lý từng khung hình.
- Vì vậy phần xử lý lâu hơn phần upload ở cả hai tốc độ: khoảng 2,5 lần ở 10 Mb/s và 25 lần ở 100 Mb/s.
- Kết luận này phụ thuộc vào video. Thời gian upload tăng theo số byte, còn thời gian xử lý tăng theo số khung hình. Video 20 MB nhưng ngắn có thể upload ở 10 Mb/s lâu hơn xử lý.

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
