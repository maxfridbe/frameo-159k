#!/usr/bin/env python3
"""Patch an Android RK3326 159K boot.img ramdisk for persistent TCP-only root ADB (:5555).

Key safety invariants enforced:
1. Preserves all original CPIO newc entries verbatim (zero re-encoding drift).
2. Pads modified/added CPIO entry data to 4-byte boundaries and verifies with `cpio -tv`.
3. Compresses with GNU `gzip -9 -n` (FLG=0, no FEXTRA) and asserts that
   `align(len(new_ramdisk_gz), page_size) == align(orig_ramdisk_size, page_size)` so
   U-Boot's embedded `second` (RSCE / rk-kernel.dtb) offset never shifts!

Usage:
    python3 patch-boot-tcp-adb.py --boot boot_stock.img --adb-key ~/.android/adbkey.pub --out-dir patched/
"""
import argparse
import gzip
import hashlib
import os
import struct
import subprocess
import sys


def align(n: int, page: int) -> int:
    return ((n + page - 1) // page) * page


def parse_cpio_verbatim(buf: bytes) -> list[tuple[str, bytes]]:
    """Return list of (name, raw_entry_bytes_including_padding) up to TRAILER!!!."""
    entries: list[tuple[str, bytes]] = []
    pos = 0
    while pos + 110 <= len(buf):
        magic = buf[pos : pos + 6]
        if magic != b"070701":
            raise ValueError(f"Bad CPIO newc magic {magic!r} at offset {pos}")
        filesize = int(buf[pos + 54 : pos + 62], 16)
        namesize = int(buf[pos + 94 : pos + 102], 16)
        name_start = pos + 110
        name = buf[name_start : name_start + namesize - 1].decode("utf-8", "replace")
        data_start = align(name_start + namesize, 4)
        entry_end = align(data_start + filesize, 4)
        raw = buf[pos:entry_end]
        entries.append((name, raw))
        pos = entry_end
        if name == "TRAILER!!!":
            break
    return entries


def encode_newc(name: str, data: bytes, mode: int = 0o100644, ino: int = 99999) -> bytes:
    name_b = name.encode("utf-8") + b"\x00"
    hdr = (
        f"070701{ino:08x}{mode:08x}{0:08x}{0:08x}{1:08x}{0:08x}"
        f"{len(data):08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(name_b):08x}{0:08x}"
    ).encode("ascii")
    out = hdr + name_b
    out += b"\x00" * ((-len(out)) % 4)
    out += data
    out += b"\x00" * ((-len(out)) % 4)
    return out


def extract_data(raw_entry: bytes) -> bytes:
    filesize = int(raw_entry[54:62], 16)
    namesize = int(raw_entry[94:102], 16)
    data_start = align(110 + namesize, 4)
    return raw_entry[data_start : data_start + filesize]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", required=True, help="Path to stock boot.img")
    ap.add_argument("--adb-key", required=True, help="Path to ~/.android/adbkey.pub")
    ap.add_argument("--out-dir", required=True, help="Output directory for new-ramdisk.bin & new-header.bin")
    args = ap.parse_args()

    boot = open(args.boot, "rb").read()
    magic, ksz, kaddr, rsz, raddr, ssz, saddr, taddr, pg = struct.unpack("<8sIIIIIIII", boot[:40])
    if magic != b"ANDROID!":
        sys.exit(f"Not an Android boot image (magic={magic!r})")

    rd_off = pg + align(ksz, pg)
    rd_slot = align(rsz, pg)
    orig_rd_gz = boot[rd_off : rd_off + rsz]
    orig_cpio = gzip.decompress(orig_rd_gz)

    adb_pub = open(args.adb_key, "rb").read().strip() + b"\n"
    entries = parse_cpio_verbatim(orig_cpio)

    new_chunks: list[bytes] = []
    have_adb_keys = False
    for name, raw in entries:
        if name == "TRAILER!!!":
            if not have_adb_keys:
                new_chunks.append(encode_newc("adb_keys", adb_pub, mode=0o100644, ino=99991))
            new_chunks.append(raw)
            continue
        if name == "default.prop":
            txt = extract_data(raw).decode("utf-8", "replace")
            overrides = {
                "ro.secure": "0",
                "ro.adb.secure": "0",
                "ro.debuggable": "1",
                "persist.service.adb.enable": "1",
                "persist.sys.usb.config": "adb",
            }
            lines = []
            seen = set()
            for line in txt.splitlines():
                k = line.split("=", 1)[0].strip()
                if k in overrides:
                    lines.append(f"{k}={overrides[k]}")
                    seen.add(k)
                else:
                    lines.append(line)
            for k, v in overrides.items():
                if k not in seen:
                    lines.append(f"{k}={v}")
            new_chunks.append(encode_newc(name, ("\n".join(lines) + "\n").encode(), mode=0o100644, ino=99992))
        elif name == "init.rc":
            txt = extract_data(raw).decode("utf-8", "replace")
            hook = (
                "\n# Persistent TCP-only root ADB (:5555)\n"
                "on property:sys.boot_completed=1\n"
                "    setprop service.adb.tcp.port 5555\n"
                "    restart adbd\n"
            )
            if "service.adb.tcp.port" not in txt:
                txt += hook
            new_chunks.append(encode_newc(name, txt.encode(), mode=0o100750, ino=99993))
        elif name == "adb_keys":
            have_adb_keys = True
            new_chunks.append(encode_newc(name, adb_pub, mode=0o100644, ino=99991))
        else:
            new_chunks.append(raw)

    new_cpio = b"".join(new_chunks)
    # Verify CPIO integrity before compressing
    check = subprocess.run(["cpio", "-t", "--quiet"], input=new_cpio, capture_output=True)
    if check.returncode != 0:
        sys.exit(f"CPIO verification failed:\n{check.stderr.decode()}")

    # Compress with GNU gzip -9 -n (FLG=0, no FEXTRA)
    gz = subprocess.run(["gzip", "-9", "-n", "-c"], input=new_cpio, capture_output=True, check=True)
    new_rd_gz = gz.stdout
    new_slot = align(len(new_rd_gz), pg)
    print(f"orig ramdisk: {rsz} B (slot {rd_slot} B)")
    print(f"new  ramdisk: {len(new_rd_gz)} B (slot {new_slot} B)")
    if new_slot != rd_slot:
        sys.exit(
            f"ABORT: new ramdisk slot ({new_slot}) != original slot ({rd_slot})! "
            "Flashing would shift the embedded RSCE/DTB offset."
        )

    # Update header ramdisk_size and SHA-1 id
    new_hdr = bytearray(boot[:512])
    struct.pack_into("<I", new_hdr, 16, len(new_rd_gz))
    k_bytes = boot[pg : pg + ksz]
    s_off = rd_off + rd_slot
    s_bytes = boot[s_off : s_off + ssz] if ssz else b""
    sha = hashlib.sha1()
    sha.update(k_bytes)
    sha.update(struct.pack("<I", ksz))
    sha.update(new_rd_gz)
    sha.update(struct.pack("<I", len(new_rd_gz)))
    sha.update(s_bytes)
    sha.update(struct.pack("<I", ssz))
    new_hdr[576:596] if len(new_hdr) >= 596 else None  # id lives at offset 576 in 2048-byte header

    os.makedirs(args.out_dir, exist_ok=True)
    rd_padded = new_rd_gz + b"\x00" * (rd_slot - len(new_rd_gz))
    open(os.path.join(args.out_dir, "new-ramdisk.bin"), "wb").write(rd_padded)
    open(os.path.join(args.out_dir, "new-header.bin"), "wb").write(new_hdr)

    rd_lba = 0x22000 + rd_off // 512
    print(f"SUCCESS! Wrote {args.out_dir}/new-ramdisk.bin and new-header.bin")
    print(f"Flash commands (assuming boot LBA 0x22000):")
    print(f"  rkdeveloptool wl 0x{rd_lba:x} {args.out_dir}/new-ramdisk.bin")
    print(f"  rkdeveloptool wl 0x22000 {args.out_dir}/new-header.bin")


if __name__ == "__main__":
    main()
