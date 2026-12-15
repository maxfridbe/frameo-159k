# Spyware Removal & Custom Boot Branding

## 1. Preinstalled Spyware & Bloatware Found on Stock 159K

Stock 159K firmware ships with **Adups FOTA** (`com.adups.fota`, widely documented Chinese OTA spyware/telemetry), proprietary Frameo, and unneeded Rockchip test/Chinese utility apps:

| Path | Package | Notes |
|---|---|---|
| `/system/app/FotaUpdate` | `com.adups.fota` / `com.adups.fota.sysoper` | **Adups FOTA spyware — remove** |
| `/system/app/RKUpdateService` | `com.rockchip.update.service` | Unwanted vendor OTA service |
| `/system/priv-app/newFrameo` | `net.frameo.frame` | Stock cloud photo frame app |
| `/system/priv-app/StressTest` | `com.cghs.stresstest` | Factory burn-in tool |
| `/system/app/DeviceTest` | `com.android.rockchip.devicetest` | Factory test tool |
| `/system/app/RkExplorer` | `com.android.rk` | Legacy file manager (replace with Material Files) |
| `/system/app/SoundRecorder` | `com.android.soundrecorder` | Unused |
| `/vendor/app/Rk4kVideoPlayer` | `android.rk.RockVideoPlayer` | Legacy video player (replace with VLC) |
| `/vendor/app/RkApkinstaller` | `com.droidlogic.appinstall` | Chinese APK installer |
| *(disable via `pm`)* | `com.android.calculator2`, `com.android.documentsui` | Optional cleanup |

Run [`scripts/debloat-159k.sh`](../scripts/debloat-159k.sh) to scrub all of these cleanly and apply the `bootanim.rc` fix in one pass:

```bash
./scripts/debloat-159k.sh <FRAME_IP>:5555
```

---

## 2. CRITICAL: Fixing Infinite Boot Animation Spin on `rk3326-863-lp3-v10`

When `net.frameo.frame` is removed or disabled on `rk3326-863-lp3-v10`, the device will **appear stuck spinning on the boot animation forever**, even though `sys.boot_completed = 1` and your launcher is running behind it!

### Root Cause
Inspecting `/system/lib64/libbootanimation.so` reveals that the vendor patched Android's `BootAnimation` to wait for a custom property **`sys.bootanim.exit`** (which stock Frameo used to set on launch) instead of exiting on Android's standard `service.bootanim.exit=1`.

### Fix (`/system/etc/init/bootanim.rc`)
Append an `on property` trigger to `/system/etc/init/bootanim.rc` (included in [`scripts/bootanim.rc`](../scripts/bootanim.rc) and installed automatically by `debloat-159k.sh`):

```rc
service bootanim /system/bin/bootanimation
    class core animation
    user graphics
    group graphics audio
    disabled
    oneshot
    writepid /dev/stune/top-app/tasks

on property:service.bootanim.exit=1
    setprop sys.bootanim.exit 1
    stop bootanim
```

---

## 3. Replacing the Boot Animation (`bootanimation.zip`)

On Android 8.1 RK3326 frames, **`/oem/media/bootanimation.zip` takes precedence over `/system/media/bootanimation.zip`**. Always replace **both**:

```bash
DEV=<FRAME_IP>:5555
adb -s "$DEV" shell /system/xbin/su 0 mount -o rw,remount /system
adb -s "$DEV" shell /system/xbin/su 0 mount -o rw,remount /oem
adb -s "$DEV" push bootanimation.zip /data/local/tmp/bootanimation.zip
adb -s "$DEV" shell /system/xbin/su 0 cp /data/local/tmp/bootanimation.zip /system/media/bootanimation.zip
adb -s "$DEV" shell /system/xbin/su 0 chmod 644 /system/media/bootanimation.zip
adb -s "$DEV" shell /system/xbin/su 0 cp /data/local/tmp/bootanimation.zip /oem/media/bootanimation.zip
adb -s "$DEV" shell /system/xbin/su 0 chmod 644 /oem/media/bootanimation.zip
adb -s "$DEV" shell rm -f /data/local/tmp/bootanimation.zip
adb -s "$DEV" shell /system/xbin/su 0 mount -o ro,remount /system
adb -s "$DEV" shell /system/xbin/su 0 mount -o ro,remount /oem
```

*(Note: Android `bootanimation.zip` files must be stored uncompressed with `zip -0`!)*

---

## 4. Replacing the Static Hardware Boot Logo (`logo.bmp`)

The initial splash shown immediately at power-on (before Android starts `bootanimation`) comes from the Rockchip `RSCE` image:

- On **`rk3326-863-lp3-v10`**, U-Boot reads `logo.bmp` & `logo_kernel.bmp` from the `RSCE` embedded inside **`/dev/block/by-name/boot`** (sectors `41990` and `46043`), and each slot is an **exact `2,074,674`-byte 8-bit 255-color 1920×1080 BMP**!
- Use [`scripts/make-boot-logo-8bit.py`](../scripts/make-boot-logo-8bit.py) to convert any 1920×1080 PNG/JPG into an exact-byte-match 8-bit BMP:

```bash
python3 scripts/make-boot-logo-8bit.py my-splash.png /tmp/logo8.bmp

DEV=<FRAME_IP>:5555
adb -s "$DEV" push /tmp/logo8.bmp /data/local/tmp/logo8.bmp
# Flash to both resource and boot RSCE (note: Android 8.1 toybox dd does NOT accept conv=notrunc)
adb -s "$DEV" shell /system/xbin/su 0 dd if=/data/local/tmp/logo8.bmp of=/dev/block/by-name/resource bs=512 seek=282
adb -s "$DEV" shell /system/xbin/su 0 dd if=/data/local/tmp/logo8.bmp of=/dev/block/by-name/resource bs=512 seek=4335
adb -s "$DEV" shell /system/xbin/su 0 dd if=/data/local/tmp/logo8.bmp of=/dev/block/by-name/boot bs=512 seek=41990
adb -s "$DEV" shell /system/xbin/su 0 dd if=/data/local/tmp/logo8.bmp of=/dev/block/by-name/boot bs=512 seek=46043
adb -s "$DEV" shell rm -f /data/local/tmp/logo8.bmp
adb -s "$DEV" shell /system/xbin/su 0 sync
```
