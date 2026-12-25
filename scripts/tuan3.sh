#!/usr/bin/env bash
# Tuần 3: thu bằng chứng cho 6 câu hỏi mạng trên bản cloud và bắt gói.
# Để dịch vụ nghỉ HƠN 15 phút (đóng cả tab trình duyệt) trước khi chạy, để đo khởi động nguội.
# Cách dùng:  bash scripts/tuan3.sh https://<frontend> https://<backend> ~/<MSSV>_test.jpg
set -uo pipefail
cd "$(dirname "$0")/.."
FE=${1:?Thiếu URL frontend}; BE=${2:?Thiếu URL backend}; IMG=${3:?Thiếu đường dẫn ảnh}
FE=${FE%/}; BE=${BE%/}; FH=${FE#https://}; BH=${BE#https://}
[ -f "$IMG" ] || { echo "Không thấy ảnh $IMG"; exit 1; }
for c in dig tcpdump tshark editcap curl; do command -v $c >/dev/null || { echo "Thiếu lệnh $c"; exit 1; }; done
OUT=network/bangchung-tuan3.txt
TMP=$(mktemp -d)
run() { echo; echo "\$ $*"; "$@" 2>&1; }
do_time() { curl -o /dev/null -s -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total}' "$BE/health" |
  awk -v n="$1" '{printf "%-12s DNS %.3f | TCP %.3f | TLS %.3f | cho server %.3f | tong %.3f s\n", n, $1, $2-$1, $3-$2, $4-$3, $5}'; }
sudo -v || exit 1
{
  echo "=== CÂU 4: khởi động nguội (DNS, TCP, TLS đã lấy hiệu)"
  do_time "Lan 1"; do_time "Lan 2"; do_time "Lan 3"
  echo; echo "=== CÂU 1: DNS công khai"
  run dig "$FH"; run dig "$BH"
  for ip in $(dig +short "$BH" | grep -E '^[0-9.]+$' | head -1); do run dig +short -x "$ip"; done
  echo; echo "=== CÂU 2: TLS"
  run curl -sv "$BE/health"
  echo; echo "=== CÂU 3: preflight CORS"
  run curl -si -X OPTIONS -H "Origin: $FE" -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: x-request-id' "$BE/api/detect/image"
  echo; echo "--- origin lạ"
  run curl -si -H 'Origin: https://evil.example' "$BE/health"
  echo; echo "=== CÂU 5: vượt giới hạn"
  run curl -s "$BE/api/config"
  head -c 23000000 /dev/zero > "$TMP/qua_nang.mp4"
  run curl -si -F "file=@$TMP/qua_nang.mp4" "$BE/api/detect/video"
  FF=$(command -v ffmpeg || backend/.venv/bin/python -c 'import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())')
  "$FF" -y -loglevel error -f lavfi -i testsrc=duration=15:size=320x240:rate=10 -pix_fmt yuv420p "$TMP/qua_dai.mp4"
  run curl -si -F "file=@$TMP/qua_dai.mp4" "$BE/api/detect/video"
} | tee "$OUT"

echo; echo "Đang bắt gói ..."
F="port 53"; for ip in $(getent ahosts "$BH" | awk '{print $1}' | sort -u); do F="$F or (tcp port 443 and host $ip)"; done
command -v resolvectl >/dev/null && sudo resolvectl flush-caches 2>/dev/null
RAW=/tmp/week3-$$.pcap
sudo timeout "${CAP:-40}" tcpdump -i any -w "$RAW" "$F" &
sleep 2
CODE=$(curl -s -m 35 -o "$TMP/kq.json" -w '%{http_code}, tong %{time_total} s, da gui %{size_upload} B' -F "file=@$IMG" "$BE/api/detect/image")
wait
# Bỏ truy vấn DNS không liên quan để không lộ các trang khác bạn đang mở.
sudo chmod a+r "$RAW"
KEEP=$(tshark -r "$RAW" -Y "dns.qry.name == \"$BH\" || tcp.port == 443" -T fields -e frame.number)
[ -n "$KEEP" ] && editcap -r -F pcapng "$RAW" network/week3.pcapng $(echo "$KEEP" | awk 'NR==1{s=p=$1;next} $1==p+1{p=$1;next} {print s"-"p; s=p=$1} END{print s"-"p}')
sudo rm -f "$RAW"
{
  echo; echo "=== CÂU 6: bắt gói (upload: $CODE)"
  python3 -c "import json;d=json.load(open('$TMP/kq.json'));print('processing_ms',d['processing_ms'],'| so doi tuong',d['count'])" 2>/dev/null
  tshark -r network/week3.pcapng -Y 'dns || tcp.flags.syn == 1 || tls.handshake.type == 1 || tls.handshake.type == 2' 2>/dev/null
  echo; echo "SNI trong ClientHello:"
  tshark -r network/week3.pcapng -Y 'tls.handshake.type == 1' -T fields -e frame.number -e ip.dst -e tls.handshake.extensions_server_name 2>/dev/null
  echo; echo "Số lần thấy tên file ảnh dạng chữ thường: $(grep -aoh 'filename=' network/week3.pcapng | wc -l)"
} | tee -a "$OUT"
rm -rf "$TMP"
echo; echo "XONG. Bằng chứng: $OUT   Gói tin: network/week3.pcapng"
