# Hardware Variants & Critical Pitfalls

Although every unit reports `ro.product.model=159K` and Android `8.1.0` (32-bit `armeabi-v7a` userspace on 64-bit RK3326), units from the same vendor/listing can contain **two completely different board revisions** with incompatible `boot` partition layouts.

---

## 1. Always Identify Your Board Variant First (Read-Only)

Run [`scripts/probe-device.sh`](../scripts/probe-device.sh) while the frame is in Rockchip `Loader` or `Maskrom` mode (`2207:330d`):

```bash
./scripts/probe-device.sh
```

It reads the `resource` partition at LBA `0xA000` (read-only) and prints the Device Tree Blob (DTB) compatible strings:
- **Variant A**: `rockchip,rk3326-evb-ai-va-v11`
- **Variant B**: `rockchip,rk3326-863-lp3-v10`

> **CRITICAL:** Never flash a `boot` image or ramdisk/header from Variant A onto Variant B (or vice versa). Doing so leaves the device with a black screen until recovered via Maskrom.

---

## 2. Partition Layout (`rk3326-863-lp3-v10`, 64 GB Samsung eMMC)

`rkdeveloptool ppt` reports 16 GPT partitions (`122,142,720` sectors total, 512-byte sectors):

| # | LBA Start | LBA End | Size | Name |
|---|---|---|---|---|
| 00 | `16384` (`0x4000`) | `24575` | 4 MiB | `uboot` |
| 01 | `24576` (`0x6000`) | `32767` | 4 MiB | `trust` |
| 02 | `32768` (`0x8000`) | `40959` | 4 MiB | `misc` |
| 03 | `40960` (`0xA000`) | `73727` | 16 MiB | `resource` |
| 04 | `73728` (`0x12000`) | `139263` | 32 MiB | `kernel` |
| 05 | `139264` (`0x22000`) | `270335` | 64 MiB | `boot` |
| 06 | `270336` (`0x42000`) | `532479` | 128 MiB | `recovery` |
| 07 | `532480` | `761855` | 112 MiB | `backup` |
| 08 | `761856` | `770047` | 4 MiB | `security` |
| 09 | `770048` | `1556479` | 384 MiB | `cache` |
| 10 | `1556480` | `4702207` | 1.5 GiB | `system` |
| 11 | `4702208` | `4734975` | 16 MiB | `metadata` |
| 12 | `4734976` | `5521407` | 384 MiB | `vendor` |
| 13 | `5521408` | `5783551` | 128 MiB | `oem` |
| 14 | `5783552` | `5784575` | 512 KiB | `frp` |
| 15 | `5784576` | `122142655` | ~55.5 GiB | `userdata` |

---

## 3. `boot` Partition & Embedded `RSCE` Layout (`rk3326-863-lp3-v10`)

On `rk3326-863-lp3-v10`, `boot` (`LBA 0x22000`) is a standard Android `ANDROID!` boot image (`page_size = 2048`):

- `kernel_size = 19,873,800` bytes
- `ramdisk_offset = 0x12f5000` → **`ramdisk_lba = 0x2b7a8`**
- `ramdisk_slot = align(ramdisk_size, 2048) = 1,476,608` bytes (`2,884` sectors)
- `second_offset = 0x145d800` (`second_size = 4,301,312` bytes) — **an embedded Rockchip `RSCE` image!**

Inside that embedded `RSCE` at `0x145d800` (and mirrored in the standalone `resource` partition at `0xA000`):

| Entry | `RSCE` Sector | `boot` Partition Sector | Size (bytes) |
|---|---|---|---|
| `rk-kernel.dtb` | `11` (`0x1600`) | `41719` | `98,226` |
| `battery_1..5.bmp`, `battery_fail.bmp` | `203..268` | `41911..41976` | ~6 KiB each |
| **`logo.bmp`** | `282` (`0x23400`) | **`41990`** | **`2,074,674`** |
| **`logo_kernel.bmp`** | `4335` (`0x21de00`) | **`46043`** | **`2,074,674`** |
| `battery_0.bmp` | `8388` (`0x418800`) | `50096` | `6,170` |

### Key Consequences
1. **Ramdisk slot size is load-bearing**: U-Boot computes the offset of `second` (`RSCE` / `rk-kernel.dtb`) from `align(ramdisk_size, 2048)` in the Android boot header. If your repacked `ramdisk.gz` shrinks below `1,474,561` bytes, `align(ramdisk_size, 2048)` shifts down by 2–6 KiB and U-Boot can no longer find `RSCE` → **black screen**. Always keep `align(len(ramdisk_gz), 2048) == 1,476,608`!
2. **Static boot logo comes from `boot` RSCE**: On Variant B (`863`), U-Boot reads `logo.bmp` & `logo_kernel.bmp` from the `RSCE` inside `boot` (sectors `41990` & `46043`), NOT only from `resource`.
3. **8-bit 255-color BMP**: `2,074,674 = 14 (BMP header) + 40 (DIB header) + 255*4 (palette) + 1920*1080*1 (8-bit indexed pixels)`. Writing a 6.2 MB 24-bit BMP overflows into `logo_kernel.bmp` and `battery_0.bmp`! Always quantize to 255 colors (`8-bit BMP`).

---

## 4. Known Quirks & Hardware Warnings

- **Do NOT run `rkdeveloptool rd` on USB-A laptop ports**: On some Linux hosts/USB-A hubs, `rkdeveloptool rd` (reboot device) can hang or leave the USB controller wedged. After flashing with `rkdeveloptool wl`, simply **unplug USB and power-cycle** the frame.
- **Stock Loader read-lock (`0xCC`)**: In Rockchip U-Boot `Loader` mode, `rkdeveloptool rl` returns `0xCC` bytes for partitions past `resource` (`kernel`, `boot`, `recovery`). To dump `boot` cleanly, use `Maskrom` mode with a read-unlimited `usbplug` (`rk3326_usbplug_v1.36-read-unlimited.bin`) via [`xrock`](https://github.com/xboot/xrock). `rkdeveloptool wl` (writes) work normally in `Loader` mode.
- **Auto-rotate disabled by default on `863`**: Variant B ships with `accelerometer_rotation = 0`. Run `adb shell settings put system accelerometer_rotation 1` (or install `PictureFrame >= 26.1215.04`, which applies it automatically on startup).
- **`/oem/media/bootanimation.zip` overrides `/system/media/bootanimation.zip`**: Always replace **both** files.
- **Direct `su 0 <cmd>`**: The rooted `su` binary expects direct arguments (`/system/xbin/su 0 pm install ...`), not `su 0 sh -c '...'` for complex quoting.
- **No ambient light sensor**: Only a 3-axis accelerometer is present (`gs_sc7a20`/`gs_mir3da`/`gs_mc3230`). Use schedule-based dimming (built into `PictureFrame`) for night dimming.
