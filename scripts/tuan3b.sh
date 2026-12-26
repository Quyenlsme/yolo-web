#!/usr/bin/env bash
# Phần còn lại của tuần 3: câu 5 (vượt giới hạn) và câu 6 (bắt gói). GHI THÊM vào bangchung-tuan3.txt.
# Cách dùng:  bash scripts/tuan3b.sh https://<backend> ~/<MSSV>_test.jpg
set -uo pipefail
cd "$(dirname "$0")/.."
BE=${1:?Thiếu URL backend}; IMG=${2:?Thiếu đường dẫn ảnh}
BE=${BE%/}; BH=${BE#https://}
[ -f "$IMG" ] || { echo "Không thấy ảnh $IMG"; exit 1; }
OUT=network/bangchung-tuan3.txt
TMP=$(mktemp -d); RAW=/tmp/week3-$$.pcap
run() { echo; echo "\$ $*"; "$@" 2>&1; }
sudo -v || exit 1
getent hosts "$BH" >/dev/null || { echo "DNS đang lỗi, kiểm tra mạng rồi chạy lại"; exit 1; }
echo "Đo thử đường lên ..."
T=$(curl -s -m 20 -o /dev/null -w '%{http_code} %{time_total}' -F "file=@$IMG" "$BE/api/detect/image")
echo "  mã và thời gian: $T"
[ "${T%% *}" = 200 ] || { echo "MẠNG CHẬM HOẶC LỖI: upload ảnh không xong trong 20 giây. Đổi sang 4G rồi chạy lại."; exit 1; }
sed -i '/^=== CÂU 5/,$d' "$OUT"   # bỏ lần đo hỏng, giữ nguyên câu 1-4
{
  echo; echo "=== CÂU 5: vượt giới hạn"
  head -c 12000000 /dev/zero > "$TMP/anh_12MB.jpg"
  run curl -si -m 90 -w '\n[ma %{http_code}, %{time_total} s, da gui %{size_upload} B]\n' -F "file=@$TMP/anh_12MB.jpg" "$BE/api/detect/image"
  FF=$(command -v ffmpeg || backend/.venv/bin/python -c 'import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())')
  "$FF" -y -loglevel error -f lavfi -i testsrc=duration=15:size=320x240:rate=10 -pix_fmt yuv420p "$TMP/video_15s.mp4" < /dev/null
  run curl -si -m 90 -w '\n[ma %{http_code}, %{time_total} s]\n' -F "file=@$TMP/video_15s.mp4" "$BE/api/detect/video"
  head -c 23000000 /dev/zero > "$TMP/video_23MB.mp4"
  run curl -si -m 60 -w '\n[ma %{http_code}, %{time_total} s, da gui %{size_upload} B]\n' -F "file=@$TMP/video_23MB.mp4" "$BE/api/detect/video"
} | tee -a "$OUT"

echo; echo "Đang bắt gói, khoảng 30 giây ..."
F="port 53"; for ip in $(getent ahosts "$BH" | awk '{print $1}' | sort -u); do F="$F or (tcp port 443 and host $ip)"; done
command -v resolvectl >/dev/null && sudo resolvectl flush-caches
sudo timeout 30 tcpdump -i any -w "$RAW" "$F" &
sleep 3
CODE=$(curl -s -m 25 -o "$TMP/kq.json" -w '%{http_code}, tong %{time_total} s, da gui %{size_upload} B' -F "file=@$IMG" "$BE/api/detect/image")
echo "upload: $CODE"
wait
sudo chmod a+r "$RAW"
# Chỉ giữ gói TCP 443 và gói DNS có tên miền của backend, để không lộ các trang khác đang mở.
python3 - "$RAW" "$TMP/loc.pcap" "${BH%%.*}" <<'PY'
import struct, sys
src, dst, name = sys.argv[1:]
data = open(src, "rb").read()
end = "<" if data[:4] in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
out, pos, total, kept = [data[:24]], 24, 0, 0
while pos + 16 <= len(data):
    size = struct.unpack(end + "I", data[pos + 8:pos + 12])[0]
    packet = data[pos + 16:pos + 16 + size]
    ip = packet[20:]                       # bỏ header "Linux cooked v2" dài 20 byte
    if ip and ip[0] >> 4 == 4:
        proto, l4 = ip[9], ip[(ip[0] & 15) * 4:]
    else:
        proto, l4 = (ip[6], ip[40:]) if len(ip) > 40 else (0, b"")
    ports = struct.unpack(">HH", l4[:4]) if len(l4) >= 4 else (0, 0)
    total += 1
    if (proto == 6 and 443 in ports) or (53 in ports and name.encode() in packet):
        out.append(data[pos:pos + 16 + size]); kept += 1
    pos += 16 + size
open(dst, "wb").write(b"".join(out))
print(f"Giu {kept}/{total} goi")
PY
editcap -F pcapng "$TMP/loc.pcap" network/week3.pcapng
{
  echo; echo "=== CÂU 6: bắt gói (upload: $CODE)"
  tshark -r network/week3.pcapng -Y 'dns || tcp.flags.syn == 1 || tls.handshake.type == 1 || tls.handshake.type == 2'
  echo; echo "SNI trong ClientHello:"
  tshark -r network/week3.pcapng -Y 'tls.handshake.type == 1' -T fields -e frame.number -e ip.dst -e tls.handshake.extensions_server_name
  echo; echo "Số lần thấy tên file ảnh dạng chữ thường: $(grep -aoh 'filename=' network/week3.pcapng | wc -l)"
} | tee -a "$OUT"
sudo rm -f "$RAW"; rm -rf "$TMP"
echo; ls -lh network/week3.pcapng && echo "XONG"
