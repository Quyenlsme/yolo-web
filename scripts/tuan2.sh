#!/usr/bin/env bash
# Tuần 2: build, chạy Compose, thu bằng chứng cho 5 câu hỏi mạng và bắt gói.
# Cách dùng:  bash scripts/tuan2.sh ~/<MSSV>_test.jpg
set -uo pipefail
cd "$(dirname "$0")/.."
IMG=$(realpath "${1:?Thiếu đường dẫn ảnh, ví dụ: bash scripts/tuan2.sh ~/20203758_test.jpg}") || exit 1
[ -f "$IMG" ] || { echo "Không thấy ảnh $IMG"; exit 1; }
for c in docker tcpdump tshark curl; do command -v $c >/dev/null || { echo "Thiếu lệnh $c"; exit 1; }; done
OUT=network/bangchung-tuan2.txt
WEB=http://localhost:8080
run() { echo; echo "\$ $*"; "$@" 2>&1; }

sudo -v || exit 1
[ -f .env ] || cp .env.example .env
if [ -z "${SKIP_BUILD:-}" ]; then docker compose build || { echo "BUILD LỖI, xem phía trên"; exit 1; }; fi
docker compose up -d --no-build || { echo "KHÔNG CHẠY ĐƯỢC"; docker compose logs --tail 30; exit 1; }
for _ in $(seq 30); do [ "$(docker compose ps --format '{{.Health}}' | grep -cx healthy)" = 2 ] && break; sleep 2; done

NET=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}' "$(docker compose ps -q backend)")
BR=br-${NET:0:12}
{
  echo "=== Trạng thái và ổ đĩa"; run docker compose ps; run docker images; run df -h .
  echo; echo "=== CÂU 1: mạng Docker"
  run docker network inspect -f '{{json .IPAM.Config}}{{range .Containers}}{{println}}{{.Name}} {{.IPv4Address}}{{end}}' "$NET"
  echo; echo "=== CÂU 2: DNS trong container frontend"
  run docker compose exec -T frontend getent hosts backend
  run docker compose exec -T frontend cat /etc/resolv.conf
  run docker compose exec -T frontend wget -O- http://localhost:8000/health
  run docker compose exec -T frontend wget -qO- http://backend:8000/health
  echo; echo "=== CÂU 3: cùng origin qua nginx"
  run curl -si "$WEB/api/config"
  echo; echo "=== CÂU 4: DNAT, và backend nghe 127.0.0.1"
  run sudo iptables -t nat -L -n
  run docker compose exec -T backend ss -ltnp
  echo; echo "--- đổi backend sang 127.0.0.1"
  BACKEND_HOST=127.0.0.1 docker compose up -d --no-build >/dev/null 2>&1; sleep 3
  run docker compose ps
  run curl -si "$WEB/api/config"
  run docker compose exec -T backend ss -ltnp
  echo; echo "--- trả lại 0.0.0.0"
  docker compose up -d --no-build >/dev/null 2>&1; sleep 3
  run curl -s -o /dev/null -w 'HTTP %{http_code}\n' "$WEB/api/config"
} | tee "$OUT"

echo; echo "Đang bắt gói trên $BR ..."
TMP=$(mktemp -d)
# Ghi ra stdout rồi chuyển cho cat: tránh lỗi quyền khi tcpdump tự mở file.
sudo timeout 12 tcpdump -i "$BR" -U -w - 2>/dev/null | cat > "$TMP/raw.pcap" &
sleep 2
CODE=$(curl -s -o "$TMP/kq.json" -w '%{http_code}' -F "file=@$IMG" "$WEB/api/detect/image")
wait
tshark -r "$TMP/raw.pcap" -Y 'tcp.port == 8000 || tcp.port == 80 || arp || dns' -F pcapng -w network/week2.pcapng 2>/dev/null
FPID=$(docker inspect -f '{{.State.Pid}}' "$(docker compose ps -q frontend)")
sudo timeout 6 nsenter -t "$FPID" -n tcpdump -l -ni any udp > "$TMP/dns.txt" 2>/dev/null &
sleep 2; docker compose exec -T frontend getent hosts backend >/dev/null; wait
{
  echo; echo "=== CÂU 5: bắt gói (upload trả mã $CODE)"
  echo "Số gói DNS trên bridge: $(tshark -r network/week2.pcapng -Y dns 2>/dev/null | wc -l)"
  echo; echo "Các gói chính trong week2.pcapng (cột đầu là số thứ tự gói):"
  tshark -r network/week2.pcapng -Y 'tcp.flags.syn == 1 || http || tcp.flags.fin == 1' 2>/dev/null
  echo; echo "Tên file ảnh nhìn thấy trong gói HTTP:"
  grep -aoh 'filename="[^"]*"' network/week2.pcapng | sort -u
  echo; echo "DNS bắt bên trong container frontend:"; cat "$TMP/dns.txt"
  run docker compose logs backend --tail 6
  run docker stats --no-stream
} | tee -a "$OUT"
rm -rf "$TMP"
echo; echo "XONG. Bằng chứng: $OUT   Gói tin: network/week2.pcapng"
