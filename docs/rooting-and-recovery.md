# Rooting & Zero-Disassembly SD Maskrom Recovery

## 1. Entering Loader Mode (Normal Units)

1. Unplug power from the frame.
2. Connect a USB data cable from your Linux PC to the frame's USB-C / OTG port.
3. Hold the recessed boot/reset button (or power/vol button depending on chassis) while plugging in power, or run `adb reboot loader` if USB debugging is already available.
4. Confirm with `./scripts/probe-device.sh` — you should see:
   ```text
   Bus XXX Device XXX: ID 2207:330d Fuzhou Rockchip Electronics Company USB download gadget
   DevNo=1  Vid=0x2207,Pid=0x330d,...  Loader
   ```

---

## 2. Zero-Disassembly SD Card Maskrom Recovery (Soft-Bricked / Black Screen)

If a bad `boot` image causes a black screen or bootloop and the frame refuses to enter Loader mode over USB, **you do NOT need to open the frame or short eMMC test pads!**

The RK3326 BootROM checks the external **SD card slot** *before* eMMC. Writing a 20 MiB SD image containing:
- `gpt_idbloader.img` (at LBA `0`, containing GPT + Rockchip `idbloader` at sector `64`)
- `uboot.img` (at `uboot` partition LBA `0x4000`)
- `trust.img` (at `trust` partition LBA `0x6000`)
- `misc.img` (at `misc` partition LBA `0x8000`) with `bootonce-bootloader` written at offset `0`

forces the frame straight into **`2207:330d` Maskrom/Loader** on power-on with zero disassembly!

### Building the Recovery SD Card
```bash
# Requires stock dumps: gpt_idbloader.img, uboot.img, trust.img
# Create a 20 MiB image and populate GPT + uboot + trust + misc(bootonce-bootloader)
dd if=/dev/zero of=/tmp/rk3326_sd_loader.img bs=1M count=20
dd if=gpt_idbloader.img of=/tmp/rk3326_sd_loader.img bs=512 seek=0 conv=notrunc
dd if=uboot.img of=/tmp/rk3326_sd_loader.img bs=512 seek=16384 conv=notrunc
dd if=trust.img of=/tmp/rk3326_sd_loader.img bs=512 seek=24576 conv=notrunc
printf "bootonce-bootloader\x00" | dd of=/tmp/rk3326_sd_loader.img bs=512 seek=32768 conv=notrunc

# Write to your SD card (DOUBLE-CHECK /dev/sdX!)
sudo dd if=/tmp/rk3326_sd_loader.img of=/dev/sdX bs=1M status=progress conv=fsync
```

### Using the Recovery SD Card
1. Insert the SD card into the frame's full-size SD slot.
2. Connect USB to your Linux PC and power on the frame.
3. The frame immediately enumerates as `2207:330d` (`Maskrom` or `Loader`).
4. If in `Maskrom`, initialize DDR + USBPlug via [`xrock`](https://github.com/xboot/xrock):
   ```bash
   ./xrock maskrom rk3326_ddr_333MHz_v2.06.bin rk3326_usbplug_v1.36-read-unlimited.bin
   ```
5. Flash your known-good `new-ramdisk.bin` and `new-header.bin` (see below).
6. **Remove the SD card**, unplug USB, and power-cycle the frame!

---

## 3. Patching `boot` for Persistent TCP-Only Root ADB (`:5555`)

On `159K` frames, enabling **TCP-only ADB** (`service.adb.tcp.port 5555`) inside the `boot` ramdisk gives permanent root ADB over Wi-Fi without ever interfering with USB host/OTG ports.

### Critical Ramdisk Rules (Lessons Learned the Hard Way!)
1. **Verbatim CPIO preservation**: Do not re-create every CPIO entry from scratch with a naive Python script — preserve the original `newc` CPIO entries verbatim and append/replace only the modified files (`default.prop`, `init.rc`, `adb_keys`), ensuring every entry's `data` is padded to a 4-byte boundary (`(-len(data)) % 4`) *after* appending `data`! Verify with `cpio -tv < ramdisk.cpio` (must report **0 errors**).
2. **Use GNU `gzip -9 -n`, NOT Python `zlib` and NOT `FEXTRA`**:
   - Python `zlib` compresses ~6 KiB tighter than GNU `gzip -9 -n`, shrinking `ramdisk_size` below `1,474,561` bytes on `rk3326-863-lp3-v10`, which shifts `align(ramdisk_size, 2048)` and breaks U-Boot's `RSCE`/`DTB` lookup!
   - Adding RFC 1952 `FEXTRA` (`FLG=4`) to pad the gzip stream causes Linux 4.4's `__gunzip()` to reject the ramdisk and bootloop at splash!
   - Plain GNU `gzip -9 -n` produces `FLG=0` and lands at ~`1,475,299` bytes so `align(len, 2048) == 1,476,608 == original_slot`!
3. **Never write to `boot` without matching your exact board variant**: Use [`scripts/patch-boot-tcp-adb.py`](../scripts/patch-boot-tcp-adb.py) against a backup of your unit's stock `boot.img` (or a verified same-DTB unit).

### Generating & Flashing the Patched Ramdisk + Header
```bash
# 1. Patch stock boot.img (adds your ~/.android/adbkey.pub + TCP :5555 adbd + root)
python3 scripts/patch-boot-tcp-adb.py \
  --boot boot_stock.img \
  --adb-key ~/.android/adbkey.pub \
  --out-dir patched_boot/

# 2. Flash ONLY the ramdisk and 512-byte header (example LBAs for rk3326-863-lp3-v10):
rkdeveloptool wl 0x2b7a8 patched_boot/new-ramdisk.bin
rkdeveloptool wl 0x22000 patched_boot/new-header.bin

# 3. Unplug USB and power-cycle (do NOT run `rkdeveloptool rd` on laptop USB-A!)
```

### Connecting Over Wi-Fi
Once booted and connected to your Wi-Fi network, find the frame's IP from your router or the frame's Wi-Fi settings:
```bash
adb connect <FRAME_IP>:5555
adb -s <FRAME_IP>:5555 shell /system/xbin/su 0 id
# Expected: uid=0(root) gid=0(root) groups=0(root)
```
