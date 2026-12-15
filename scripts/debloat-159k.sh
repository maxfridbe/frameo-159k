#!/usr/bin/env bash
# Remove preinstalled Adups FOTA spyware, stock Frameo, and unneeded vendor bloat
# from a rooted 159K frame, and install the bootanim.rc exit fix.
#
# Usage: ./debloat-159k.sh <FRAME_IP>:5555
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <FRAME_IP>:5555" >&2
  exit 1
fi

DEV="$1"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

adb connect "$DEV"
adb -s "$DEV" shell /system/xbin/su 0 id

echo "=== Remounting /system, /vendor, /oem read-write ==="
adb -s "$DEV" shell /system/xbin/su 0 mount -o rw,remount /system
adb -s "$DEV" shell /system/xbin/su 0 mount -o rw,remount /vendor
adb -s "$DEV" shell /system/xbin/su 0 mount -o rw,remount /oem

echo "=== Removing Adups FOTA spyware, stock Frameo, and vendor bloat ==="
adb -s "$DEV" shell /system/xbin/su 0 rm -rf \
  /system/app/FotaUpdate \
  /system/app/RKUpdateService \
  /system/app/DeviceTest \
  /system/app/RkExplorer \
  /system/app/SoundRecorder \
  /system/priv-app/newFrameo \
  /system/priv-app/StressTest \
  /vendor/app/Rk4kVideoPlayer \
  /vendor/app/RkApkinstaller

for pkg in \
  com.adups.fota \
  com.adups.fota.sysoper \
  com.rockchip.update.service \
  com.android.rockchip.devicetest \
  com.android.rk \
  com.android.soundrecorder \
  net.frameo.frame \
  com.cghs.stresstest \
  android.rk.RockVideoPlayer \
  com.droidlogic.appinstall \
  com.android.calculator2 \
  com.android.documentsui; do
  adb -s "$DEV" shell /system/xbin/su 0 pm disable-user --user 0 "$pkg" 2>/dev/null || true
done

echo "=== Installing /system/etc/init/bootanim.rc fix (sys.bootanim.exit) ==="
adb -s "$DEV" push "$SCRIPT_DIR/bootanim.rc" /data/local/tmp/bootanim.rc
adb -s "$DEV" shell /system/xbin/su 0 cp /data/local/tmp/bootanim.rc /system/etc/init/bootanim.rc
adb -s "$DEV" shell /system/xbin/su 0 chmod 644 /system/etc/init/bootanim.rc
adb -s "$DEV" shell rm -f /data/local/tmp/bootanim.rc

echo "=== Enabling hardware accelerometer auto-rotate ==="
adb -s "$DEV" shell settings put system accelerometer_rotation 1

adb -s "$DEV" shell /system/xbin/su 0 mount -o ro,remount /system 2>/dev/null || true
adb -s "$DEV" shell /system/xbin/su 0 mount -o ro,remount /vendor 2>/dev/null || true
adb -s "$DEV" shell /system/xbin/su 0 mount -o ro,remount /oem 2>/dev/null || true
adb -s "$DEV" shell /system/xbin/su 0 sync

echo "Debloat and bootanim.rc fix complete on $DEV!"
