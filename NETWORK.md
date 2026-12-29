# Phân tích mạng

Mỗi câu gồm lệnh đã chạy, bằng chứng (output hoặc ảnh) và câu trả lời. Ảnh để trong `network/images/`.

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

Môi trường đo: Ubuntu, Docker Engine 29.10.2, chạy bằng `docker compose up`. Output đầy đủ nằm trong `network/bangchung-tuan2.txt`.

### Câu 1. Mạng Docker

```bash
docker network inspect yolo-web_appnet
```

**Bằng chứng**

```text
[{"Subnet":"172.18.0.0/16","Gateway":"172.18.0.1"}]
yolo-web-backend-1 172.18.0.2/16
yolo-web-frontend-1 172.18.0.3/16
```

**Trả lời**

- **Địa chỉ:** subnet `172.18.0.0/16`, gateway `172.18.0.1` (chính là interface bridge trên máy host), backend `172.18.0.2`, frontend `172.18.0.3`.
- **Dải private:** `172.16.0.0/12`, tức từ 172.16.0.0 đến 172.31.255.255, theo RFC 1918.
- **Vì sao hai máy trùng địa chỉ container mà không xung đột:** mỗi máy có bridge ảo riêng, địa chỉ này chỉ có ý nghĩa bên trong bridge đó. Khi gói ra ngoài, máy host đổi địa chỉ nguồn sang địa chỉ của mình bằng luật MASQUERADE (xem câu 4), nên mạng bên ngoài không bao giờ thấy `172.18.0.x`.

### Câu 2. DNS theo tên service

```bash
docker compose exec frontend getent hosts backend
docker compose exec frontend cat /etc/resolv.conf
docker compose exec frontend wget -O- http://localhost:8000/health
docker compose exec frontend wget -qO- http://backend:8000/health
```

**Bằng chứng**

```text
172.18.0.2        backend  backend

nameserver 127.0.0.11
# ExtServers: [host(127.0.0.53)]

Connecting to localhost:8000 ([::1]:8000)
wget: can't connect to remote host: Connection refused

{"status":"ok","model":"yolo26n"}
```

**Trả lời**

- **Phân giải tên:** `backend` thành `172.18.0.2`, do DNS server nội bộ của Docker tại `127.0.0.11` trả lời. Với tên bên ngoài, server này hỏi tiếp DNS của máy host (`127.0.0.53`).
- **Vì sao `localhost:8000` thất bại:** mỗi container có network namespace riêng, gồm interface loopback riêng. `localhost` trong container frontend là chính nó, và ở đó không có tiến trình nào nghe cổng 8000, nên kết nối bị từ chối. Gọi qua tên `backend` thì thành công.

### Câu 3. React chạy ở đâu và vai trò của nginx

```bash
curl -si http://localhost:8080/api/config
```

**Bằng chứng**

```text
HTTP/1.1 200 OK
Server: nginx/1.30.9
Content-Type: application/json
x-request-id: e1b0c37b3b59

{"model":"yolo26n","default_conf":0.25,"max_image_mb":10.0,"max_video_mb":20.0,"max_video_seconds":10.0}
```

Response có `Server: nginx` nhưng cũng có `x-request-id` do FastAPI tạo ra, chứng tỏ nginx đã chuyển tiếp request tới backend.

**Trả lời**

- **React chạy trong trình duyệt của người dùng.** Container frontend chỉ có nginx gửi file HTML, JS, CSS đã build; Node.js không còn trong image chạy thật.
- **Vì sao cần nginx chuyển tiếp `/api/`:** trình duyệt nằm ngoài mạng Docker, không phân giải được tên `backend`, và cổng 8000 cũng không được publish ra máy host. nginx nằm trong mạng Docker nên gọi được `http://backend:8000` thay cho trình duyệt.
- **Vì sao hết lỗi CORS:** trang web và API cùng đến từ `http://localhost:8080`, tức cùng origin, nên trình duyệt không áp dụng kiểm tra CORS. Đoạn nginx gọi backend là giữa hai server, không liên quan đến CORS.

### Câu 4. DNAT và địa chỉ lắng nghe

```bash
docker compose ps
sudo iptables -t nat -L -n
BACKEND_HOST=127.0.0.1 docker compose up -d
docker compose exec backend ss -ltnp
```

**Bằng chứng**

```text
yolo-web-backend-1    Up (healthy)   8000/tcp
yolo-web-frontend-1   Up (healthy)   0.0.0.0:8080->80/tcp, [::]:8080->80/tcp

Chain POSTROUTING
MASQUERADE  all  --  172.18.0.0/16   0.0.0.0/0
Chain DOCKER
DNAT        tcp  --  0.0.0.0/0       0.0.0.0/0    tcp dpt:8080 to:172.18.0.3:80
```

| Backend lắng nghe | `ss -ltnp` trong container | Health check | Request qua nginx |
|---|---|---|---|
| `0.0.0.0` | `0.0.0.0:8000` | healthy | 200 |
| `127.0.0.1` | `127.0.0.1:8000` | healthy | **502 Bad Gateway** |

**Trả lời**

- **Luật DNAT:** gói TCP tới cổng 8080 được đổi đích thành `172.18.0.3:80`. Nó tương ứng một dòng cấu hình tĩnh trong bảng NAT/PAT của router:

| Địa chỉ phía ngoài | Địa chỉ phía trong |
|---|---|
| `<IP máy host>:8080` | `172.18.0.3:80` |

- **Khác với bảng PAT động trong bài giảng:** dòng này có sẵn từ khi publish cổng, cho phép kết nối đi từ ngoài vào. Chiều container đi ra ngoài do luật MASQUERADE đảm nhiệm, và các dòng cổng tạm được tạo khi có kết nối.
- **Backend không có luật DNAT** vì không publish cổng, nên bên ngoài không gọi thẳng được.
- **Health check vẫn qua khi nghe `127.0.0.1`,** vì lệnh kiểm tra chạy bên trong container backend và gọi đúng `127.0.0.1:8000`. Trong khi đó nginx kết nối tới `172.18.0.2:8000`, nơi không có socket nào lắng nghe, nên trả 502. Vì vậy trạng thái `healthy` chưa đủ để kết luận container khác gọi được.

### Câu 5. Bắt gói trên bridge

```bash
NET=$(docker network ls -q -f name=appnet)
sudo tcpdump -i br-$NET -w /tmp/week2.pcap
curl -F "file=@20203758_test.jpg" http://localhost:8080/api/detect/image
```

**Bằng chứng:** file `network/week2.pcapng`, các gói chính:

| Gói số | Từ | Tới | Nội dung |
|---|---|---|---|
| 1, 2 | 172.18.0.1:60386 | 172.18.0.3:80 | SYN, SYN-ACK giữa client và nginx |
| 112 | 172.18.0.1:60386 | 172.18.0.3:80 | `POST /api/detect/image`, ảnh JPEG |
| 115 | 172.18.0.3:40950 | 172.18.0.2:8000 | SYN từ nginx tới backend |
| 116 | 172.18.0.2:8000 | 172.18.0.3:40950 | SYN-ACK từ backend |
| 189 | 172.18.0.3:40950 | 172.18.0.2:8000 | `POST /api/detect/image` do nginx chuyển tiếp |
| 1499 | 172.18.0.2:8000 | 172.18.0.3:40950 | `200 OK`, JSON 4 397 295 byte |
| 1582 | 172.18.0.3:80 | 172.18.0.1:60386 | `200 OK`, JSON về client |

DNS bắt bên trong container frontend bằng `nsenter`:

```text
lo  127.0.0.1.39889 > 127.0.0.11.45265: UDP, length 25
lo  127.0.0.11.53 > 127.0.0.1.39889: 1/0/0 A 172.18.0.2
```

**Trả lời**

- **DNS:** không có gói DNS nào trên bridge. DNS server `127.0.0.11` nằm trên loopback của chính container nên truy vấn không đi ra bridge, và nginx đã phân giải tên `backend` từ lúc khởi động. Muốn thấy truy vấn phải bắt gói bên trong container.
- **Có hai kết nối TCP riêng:** client với nginx (cổng 80) và nginx với backend (cổng 8000). nginx nhận xong ảnh (gói 112) rồi mới mở kết nối thứ hai (gói 115). Đây là đặc điểm của reverse proxy.
- **Thời gian:** từ gói POST tới backend (0,015 s) đến khi nhận xong response (0,350 s) là khoảng 0,335 s, gồm giải mã ảnh, YOLO và nén ảnh kết quả.
- **HTTP không mã hóa:** trong file đọc được cả ảnh, JSON và tên file `20203758_test.jpg`. Đây là điểm so sánh với bản HTTPS ở Tuần 3.

## Tuần 3

Bản cloud chạy trên Render: frontend `https://yolo-20203758-web.onrender.com`, backend `https://yolo-20203758.onrender.com`. Output đầy đủ nằm trong `network/bangchung-tuan3.txt`.

### Câu 1. DNS công khai

```bash
dig yolo-20203758-web.onrender.com
dig yolo-20203758.onrender.com
dig +short -x 216.24.57.16
```

**Bằng chứng**

```text
yolo-20203758-web.onrender.com.  377  IN CNAME  gcp-us-west1-1.origin.onrender.com.
gcp-us-west1-1.origin.onrender.com.  295  IN CNAME  gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net.
gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net.  183  IN A  216.24.57.16
gcp-us-west1-1.origin.onrender.com.cdn.cloudflare.net.  183  IN A  216.24.57.18

yolo-20203758.onrender.com.  134  IN CNAME  gcp-us-west1-1.origin.onrender.com.
(các bản ghi tiếp theo giống trên, cùng hai địa chỉ 216.24.57.16 và 216.24.57.18)

216.24.57.16  ->  ip-216-24-57-16.ingress.render.com.
```

**Trả lời**

- **Loại bản ghi:** hai bản ghi CNAME nối tiếp nhau, sau đó là hai bản ghi A.
- **TTL:** từ 134 đến 377 giây tùy bản ghi. Đây là thời gian còn lại trong cache của DNS server, nên giảm dần giữa các lần hỏi.
- **Đây là IP của proxy, không phải của container:**
  - Frontend là file tĩnh, backend là container Docker, nhưng cả hai trỏ về **cùng hai địa chỉ IP**. Proxy phân biệt chúng bằng tên miền trong SNI và header Host.
  - Tên ngược của IP có chữ `ingress`, tức cổng vào của Render, và chuỗi CNAME đi qua `cdn.cloudflare.net`.
  - Response có `server: cloudflare` cùng với `x-render-origin-server: uvicorn`: proxy đứng trước, uvicorn đứng sau.

![Header của POST trên cloud](network/images/post-cloud.png)

### Câu 2. TLS

```bash
curl -sv https://yolo-20203758.onrender.com/health
```

**Bằng chứng**

```text
* SSL connection using TLSv1.3 / TLS_AES_256_GCM_SHA384 / X25519MLKEM768 / id-ecPublicKey
* ALPN: server accepted h2
*   subject: CN=onrender.com
*   start date: Nov 19 21:53:13 2026 GMT
*   expire date: Feb 17 22:53:10 2027 GMT
*   issuer: C=US; O=Google Trust Services; CN=WE1
*   subjectAltName: "yolo-20203758.onrender.com" matches cert's "*.onrender.com"
```

**Trả lời**

| Mục | Giá trị |
|---|---|
| Phiên bản | TLS 1.3 |
| Bộ mã | `TLS_AES_256_GCM_SHA384`, trao đổi khóa `X25519MLKEM768` |
| Tổ chức cấp | Google Trust Services (WE1) |
| Thời hạn | 19/11/2026 đến 17/02/2027, khoảng 90 ngày |
| ALPN | `h2`, tức HTTP/2 |

- Chứng chỉ cấp cho `*.onrender.com`, dùng chung cho nhiều dịch vụ, và do proxy trình ra. FastAPI không có chứng chỉ và chỉ nói HTTP.
- **Số RTT trước khi gửi byte HTTP đầu tiên: 2 RTT**, gồm 1 RTT bắt tay TCP và 1 RTT bắt tay TLS 1.3, chưa tính DNS. Với TLS 1.2 sẽ là 3 RTT. Trong `week3.pcapng`, một RTT khoảng 35 ms (gói 9 đến gói 10).

### Câu 3. CORS trên cloud

**Bằng chứng**

![Thứ tự preflight rồi POST](network/images/cloud-network.png)

![Header của preflight](network/images/preflight-cloud.png)

```text
OPTIONS /api/detect/image  ->  HTTP/2 200
access-control-allow-origin: https://yolo-20203758-web.onrender.com
access-control-allow-methods: GET, POST
access-control-allow-headers: Accept, Accept-Language, Content-Language, Content-Type, X-Request-ID
access-control-max-age: 600
```

**Trả lời**

- **Vì sao tuần 2 không cần mà tuần 3 lại cần:** ở tuần 2, nginx phục vụ cả trang web lẫn `/api/` trên cùng `http://localhost:8080`. Trên cloud, frontend và backend là hai dịch vụ ở hai tên miền khác nhau, tức khác origin, nên backend phải cho phép origin của frontend.
- **Preflight:** trình duyệt gửi `OPTIONS` trước vì request có header tự đặt `X-Request-ID`. Bản thân `multipart/form-data` không gây ra preflight. Lần đo này preflight mất 346 ms; `max-age: 600` cho phép trình duyệt nhớ kết quả 10 phút.
- **Chỉ mở cho đúng frontend:** thử gửi `Origin: https://evil.example`, server vẫn trả 200 nhưng không có `access-control-allow-origin`, nên trình duyệt sẽ không cho trang lạ đọc kết quả.

### Câu 4. Khởi động nguội

```bash
curl -o /dev/null -s -w "dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} firstbyte=%{time_starttransfer} total=%{time_total}\n" https://yolo-20203758.onrender.com/health
```

**Bằng chứng** (`network/khoi-dong-nguoi.txt`, đo sau khi dịch vụ đã ngủ)

```text
Lan 1: dns=0.113003 connect=0.148447 tls=0.205546 firstbyte=17.530024 total=17.530125 ma=200
Lan 2: dns=0.010423 connect=0.045008 tls=0.095324 firstbyte=0.205681 total=0.205813 ma=200
Lan 3: dns=0.011674 connect=0.046939 tls=0.091778 firstbyte=0.187674 total=0.187819 ma=200
```

**Trả lời**

Các giá trị của curl là thời gian cộng dồn, nên phải lấy hiệu:

| Giai đoạn | Lần 1 (ngủ) | Lần 2 | Lần 3 |
|---|---|---|---|
| DNS | 0,113 s | 0,010 s | 0,012 s |
| TCP | 0,035 s | 0,035 s | 0,035 s |
| TLS | 0,057 s | 0,050 s | 0,045 s |
| **Chờ server** | **17,324 s** | 0,110 s | 0,096 s |
| Tổng | 17,530 s | 0,206 s | 0,188 s |

- **Khởi động nguội làm chậm giai đoạn chờ server.** TCP và TLS gần như không đổi, vì hai bước đó kết thúc ở proxy, vốn luôn chạy. Proxy giữ request lại cho đến khi container khởi động và nạp xong mô hình.
- DNS lần 1 chậm hơn vì chưa có trong cache của máy.
- Lần đo ngày 25/12 cho kết quả tương tự: chờ server 18,0 s ở lần đầu, 0,13 s ở lần sau.

### Câu 5. Vượt giới hạn trên cloud

**Bằng chứng**

```text
Ảnh 12 MB   -> HTTP/2 413   {"detail":"File vượt giới hạn 10 MB."}
               server: cloudflare, x-render-origin-server: uvicorn, x-request-id: 8c4eb0f349ee
Video 15 s  -> HTTP/2 422   {"detail":"Video dài hơn giới hạn 5 giây."}
               server: cloudflare, x-render-origin-server: uvicorn, x-request-id: c0d61ab9650e
Video 23 MB -> mã 000, hết 60 s, đã gửi 21 724 961 B
```

**Trả lời**

- **Mã trạng thái:** 413 cho file quá nặng, 422 cho video quá dài.
- **Do FastAPI trả về, không phải proxy.** Nội dung là JSON tiếng Việt do ứng dụng viết, có `x-request-id` do ứng dụng sinh ra và `x-render-origin-server: uvicorn`. Header `server: cloudflare` có ở mọi response vì response nào cũng đi qua proxy, nên không dùng riêng nó để kết luận được.
- **Trường hợp 23 MB phát hiện một lỗi:** client không nhận được mã nào, dù khi chạy trực tiếp với uvicorn thì nhận 413. Phiên bản đầu của backend trả 413 ngay khi thấy `Content-Length` quá lớn mà không đọc body. Nguyên nhân nhiều khả năng là proxy vẫn chờ gửi hết body nên bị kẹt.
- **Cách sửa:** backend đọc bỏ phần body rồi mới trả 413 (`guard_and_log` trong `backend/app/main.py`). Kết quả đo lại trên cloud sau khi sửa: mã 413 sau 10,13 s, đã gửi đủ 23 000 210 B, nội dung `{"detail":"File vượt giới hạn kích thước."}`.

### Câu 6. Bắt gói bản cloud

```bash
sudo tcpdump -i any -w week3.pcap "port 53 or (tcp port 443 and host 216.24.57.16)"
curl -F "file=@20203758_test.jpg" https://yolo-20203758.onrender.com/api/detect/image
```

**Bằng chứng:** file `network/week3.pcapng`, đã lọc chỉ giữ kết nối tới backend. Các gói chính:

| Gói số | Từ | Tới | Nội dung |
|---|---|---|---|
| 3 | 192.168.1.74 | 116.97.90.124:53 | Truy vấn DNS bản ghi A của `yolo-20203758.onrender.com` |
| 5 | 116.97.90.124:53 | 192.168.1.74 | Trả lời: CNAME, CNAME, A 216.24.57.16 |
| 9, 10, 11 | 192.168.1.74:60784 | 216.24.57.16:443 | Bắt tay TCP: SYN, SYN-ACK, ACK |
| 12 | 192.168.1.74 | 216.24.57.16 | ClientHello, SNI `yolo-20203758.onrender.com` |
| 14 | 216.24.57.16 | 192.168.1.74 | ServerHello, TLS 1.3 |
| 16 trở đi | hai chiều | | Application Data đã mã hóa |

Gói 1, 2, 6, 8 là truy vấn giữa ứng dụng và DNS cục bộ `127.0.0.53` của Ubuntu. Upload trả mã 200, mất 3,17 s.

**Trả lời**

| Thông tin | Tuần 2 (HTTP) | Tuần 3 (HTTPS) |
|---|---|---|
| IP, cổng, thời điểm, dung lượng | Thấy | Thấy (gửi khoảng 1,95 MB, nhận khoảng 4,5 MB) |
| Tên miền | Thấy (header Host) | Thấy (truy vấn DNS và SNI) |
| Phương thức, đường dẫn, header | Thấy | Không |
| Ảnh, tên file, kết quả JSON | Thấy | Không |

- Tìm chuỗi `20203758_test` trong `week2.pcapng` thì thấy, trong `week3.pcapng` thì không. Tên file ảnh vẫn được gửi đi nhưng nằm trong phần TLS đã mã hóa.
- Người nghe lén vẫn biết máy này đang dùng dịch vụ nào, vào lúc nào và trao đổi bao nhiêu dữ liệu. DNS mã hóa và Encrypted ClientHello che được tên miền, nhưng không che được IP và dung lượng.
