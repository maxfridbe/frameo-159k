#!/usr/bin/env bash
# Safely identify a connected Rockchip RK3326 159K frame (read-only).
set -euo pipefail

echo "=== 1. USB Check (Rockchip / Android) ==="
lsusb | grep -iE "2207:|18d1:|rockchip|fuzhou|android" || echo "No Rockchip or Android USB devices found."

echo ""
echo "=== 2. rkdeveloptool ld ==="
RK_OUT=$(rkdeveloptool ld 2>&1 || true)
echo "$RK_OUT"

if echo "$RK_OUT" | grep -q "DevNo="; then
  echo ""
  echo "=== 3. Board DTB Identification (Read-Only from resource LBA 0xA000) ==="
  TMP_RES=$(mktemp /tmp/probe_res.XXXXXX.bin)
  trap 'rm -f "$TMP_RES"' EXIT
  rkdeveloptool rl 0xA000 262144 "$TMP_RES" >/dev/null 2>&1 || true
  python3 - "$TMP_RES" <<'PY'
import hashlib, re, struct, sys
d = open(sys.argv[1], "rb").read()
fdt = d.find(b"\xd0\x0d\xfe\xed")
if fdt >= 0:
    sz = struct.unpack(">I", d[fdt+4:fdt+8])[0]
    strs = [m.group(0).decode("ascii", "ignore") for m in re.finditer(rb"[A-Za-z0-9_.\-/ ]{6,}", d[fdt:fdt+256])]
    print(f"FDT offset: 0x{fdt:x}, size: {sz} bytes")
    print("Board DTB strings:", strs[:6])
    print("DTB SHA-256:", hashlib.sha256(d[fdt:fdt+sz]).hexdigest())
else:
    print("Could not locate FDT header in resource partition.")
PY
fi

echo ""
echo "=== 4. ADB Devices ==="
adb devices
