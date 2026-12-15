# frameo-159k

Hardware teardowns, board-variant notes, zero-disassembly recovery procedures, debloating/spyware removal, and a complete DIY guide for turning **15.6" Rockchip RK3326 "159K" Android 8.1 digital photo frames** (commonly sold with Frameo firmware) into a private, open-source, auto-updating smart picture frame.

> **Disclaimer:** Modifying eMMC partitions (`boot`, `resource`, `/system`) carries risk of bricking your device if the wrong board variant image is flashed. Always identify your board DTB and back up your stock partitions first.

---

## Hardware Variants Discovered

Units sold under the exact same **`159K`** model string (`ro.product.model=159K`, Android 8.1.0, ARMv7 userspace on 64-bit RK3326) ship with **at least two incompatible motherboard/firmware variants**:

| Feature | Variant A: `rk3326-evb-ai-va-v11` | Variant B: `rk3326-863-lp3-v10` |
|---|---|---|
| **DTB Compatible String** | `rockchip,rk3326-evb-ai-va-v11` | `rockchip,rk3326-863-lp3-v10` |
| **eMMC Storage** | 32 GB / 64 GB | 64 GB Samsung (`122,142,720` sectors) |
| **`boot` Kernel Size** | ~22.7–22.8 MiB | `19,873,800` bytes |
| **`boot` Ramdisk Slot** | Unit-specific | LBA `0x2b7a8`, slot `1,476,608` bytes |
| **`RSCE` DTB Offset** | `0x800` | `0x1600` (includes battery BMPs) |
| **Static Boot Splash (`logo.bmp`)** | 24-bit RGB BMP in `resource` | **8-bit 255-color BMP (`2,074,674` B)** inside **`boot`** RSCE (`0x145d800`, sectors `41990` & `46043`) |
| **Boot Animation Exit Quirk** | Standard `service.bootanim.exit=1` | Modified `libbootanimation.so` waits for `sys.bootanim.exit=1` (spins forever if Frameo is removed without `bootanim.rc` fix!) |
| **Stock Auto-Rotate Setting** | `accelerometer_rotation=1` | `accelerometer_rotation=0` (hardware accelerometer present, disabled by default) |

### Onboard I2C Hardware Inventory (Both Variants)
- **`rk809`** (`0-0020`) — PMIC & audio codec
- **`gs_sc7a20` / `gs_mir3da` / `gs_mc3230`** (`1-0018` / `1-0027` / `1-004c`) — 3-axis accelerometer (only hardware sensor; **no** ambient light or proximity sensor)
- **`gslX680-pad`** (`1-0040`) — capacitive touchscreen controller
- **`hym8563`** (`1-0051`) — hardware real-time clock (RTC)
- **`lt8911exb`** (`2-0029`) — MIPI-to-eDP display bridge (1920×1080 panel)

---

## Documentation

1. **[Hardware Variants & Pitfalls](docs/hardware-variants.md)** — GPT layouts, DTB identification, `boot`-embedded `RSCE`, why images from Variant A brick Variant B, and USB-A `rkdeveloptool rd` warnings.
2. **[Rooting & Zero-Disassembly SD Maskrom Recovery](docs/rooting-and-recovery.md)** — Entering Loader/Maskrom without opening the frame, building a 20 MiB SD Maskrom trigger card, verbatim CPIO + GNU `gzip -9 -n` ramdisk slot-alignment rules, and enabling TCP-only root ADB (`:5555`).
3. **[Spyware Removal & Custom Boot Branding](docs/debloat-and-boot.md)** — Removing Adups FOTA (`com.adups.fota`), stock Frameo, and Rockchip bloat; fixing the infinite boot-animation spin (`bootanim.rc`); replacing `/system/media` + `/oem/media` boot animations and 8-bit `boot` RSCE static logos.
4. **[DIY Private PictureFrame Build Guide](docs/diy-pictureframe.md)** — Installing the full open-source app suite with automatic GitHub updates via Obtainium.

---

## Open-Source Software Stack

Everything needed to turn a 159K into a fast, zero-cloud, auto-updating picture frame:

| App | Purpose | Source |
|---|---|---|
| **[PictureFrame](https://github.com/maxfridbe/PictureFrame)** | Native Rust + OpenGL ES 2.0 slideshow, Ken Burns motion, GPU blurred fill, Night Mode (~2700K), Alarm/Timer/Weather/Radio/Satellite widgets, Android Quick Share, iOS Share Sheet, Google Drive sync, LAN Web Portal | ARMv7 GitHub Releases |
| **[SSLauncher](https://github.com/maxfridbe/SSLauncher)** | Minimalist floating-bar Android launcher designed for wall/desk picture frames (left bar in landscape, bottom bar in portrait, volume keys) | ARMv7 GitHub Releases |
| **[Obtainium](https://github.com/ImranR98/Obtainium)** | Automated daily background updates directly from GitHub Releases (pre-configured templates in [`obtainium/`](obtainium/)) | GitHub Releases |
| **[NewPipe](https://github.com/TeamNewPipe/NewPipe)** | Ad-free YouTube playback (launched automatically when YouTube links are shared to PictureFrame) | GitHub Releases |
| **[VLC for Android](https://www.videolan.org/vlc/download-android.html)** | Local/network video playback (`armeabi-v7a`) | Official APK |
| **[Firefox](https://www.mozilla.org/firefox/mobile/) + uBlock Origin** | Ad-free web browsing (`armeabi-v7a`) | Mozilla Releases |
| **[Material Files](https://github.com/zhanghai/MaterialFiles)** | Clean open-source file manager | GitHub Releases |
| **[Vibe IRIX](https://github.com/maxfridbe/vibe_irix)** *(optional)* | Retro SGI IRIX desktop environment for Android/Linux/Web | GitHub Releases |

---

## Included Helper Scripts

All scripts in [`scripts/`](scripts/) are generic and contain no personal data, keys, or private network addresses:

- [`scripts/probe-device.sh`](scripts/probe-device.sh) — Safely identifies Rockchip USB mode (`Loader`/`Maskrom`) and prints the board DTB string (read-only).
- [`scripts/patch-boot-tcp-adb.py`](scripts/patch-boot-tcp-adb.py) — Verbatim CPIO ramdisk patcher + GNU `gzip -9 -n` slot-aligned header builder for TCP-only root ADB (`:5555`).
- [`scripts/make-boot-logo-8bit.py`](scripts/make-boot-logo-8bit.py) — Converts any 1920×1080 image into an exact `2,074,674`-byte 8-bit 255-color BMP for `rk3326-863-lp3-v10` `boot`/`resource` RSCE.
- [`scripts/debloat-159k.sh`](scripts/debloat-159k.sh) — Removes preinstalled Adups FOTA / Frameo / Rockchip bloatware and installs the `bootanim.rc` exit fix over ADB.
- [`scripts/bootanim.rc`](scripts/bootanim.rc) — Drop-in `/system/etc/init/bootanim.rc` fix for the `sys.bootanim.exit` hang.
- [`obtainium/`](obtainium/) — Ready-to-import Obtainium JSON configs for `PictureFrame`, `SSLauncher`, `NewPipe`, and `VLC`.

---

## License

MIT — see [LICENSE](LICENSE).
