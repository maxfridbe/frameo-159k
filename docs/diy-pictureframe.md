# DIY Private PictureFrame Build Guide

Once your 159K is rooted (TCP ADB `:5555`) and debloated, you can turn it into a completely private, zero-subscription, auto-updating smart picture frame using our open-source app suite.

---

## 1. Download the ARMv7 APKs

All 159K units run 32-bit **`armeabi-v7a`** Android 8.1 userspace (API 27):

1. **[PictureFrame](https://github.com/maxfridbe/PictureFrame/releases/latest)** — `PictureFrame-*-armv7.apk`
2. **[SSLauncher](https://github.com/maxfridbe/SSLauncher/releases/latest)** — `SSLauncher-*-armv7.apk`
3. **[Obtainium](https://github.com/ImranR98/Obtainium/releases/latest)** — `app-armeabi-v7a-release.apk`
4. **[NewPipe](https://github.com/TeamNewPipe/NewPipe/releases/latest)** — `NewPipe_v*.apk` (universal)
5. **[VLC for Android](https://get.videolan.org/vlc-android/)** — `VLC-Android-*-armeabi-v7a.apk`
6. **[Firefox for Android](https://archive.mozilla.org/pub/fenix/releases/)** — `fenix-*-android-armeabi-v7a.apk`
7. **[Material Files](https://github.com/zhanghai/MaterialFiles/releases/latest)** — `app-release.apk`
8. **[Vibe IRIX](https://github.com/maxfridbe/vibe_irix/releases/latest)** *(optional)* — `vibe-irix-*-armv7-release.apk`

---

## 2. Install & Grant Permissions Over ADB

```bash
DEV=<FRAME_IP>:5555

for apk in *.apk; do
  adb -s "$DEV" push "$apk" /data/local/tmp/pkg.apk
  adb -s "$DEV" shell /system/xbin/su 0 pm install -r -g /data/local/tmp/pkg.apk
  adb -s "$DEV" shell rm -f /data/local/tmp/pkg.apk
done

# Set SSLauncher as default Home launcher
adb -s "$DEV" shell /system/xbin/su 0 cmd package set-home-activity \
  com.vibecoding.frame159klauncher/com.vibecoding.aeezolauncher.MainActivity

# Grant overlay, unknown-sources install (Obtainium), and storage permissions
adb -s "$DEV" shell /system/xbin/su 0 appops set com.vibecoding.frame159klauncher SYSTEM_ALERT_WINDOW allow
adb -s "$DEV" shell /system/xbin/su 0 appops set dev.imranr.obtainium REQUEST_INSTALL_PACKAGES allow
adb -s "$DEV" shell /system/xbin/su 0 pm grant com.vibecoding.frameviewer android.permission.READ_EXTERNAL_STORAGE
adb -s "$DEV" shell /system/xbin/su 0 pm grant com.vibecoding.frameviewer android.permission.WRITE_EXTERNAL_STORAGE

# Enable hardware accelerometer auto-rotate (disabled by default on rk3326-863-lp3-v10)
adb -s "$DEV" shell settings put system accelerometer_rotation 1

# Set a friendly hostname / Quick Share display name
adb -s "$DEV" shell settings put global device_name "PictureFrame"
```

---

## 3. Configure Automated Daily Updates with Obtainium

Push the pre-configured Obtainium JSON files from [`obtainium/`](../obtainium/) to automatically track GitHub Releases for **PictureFrame**, **SSLauncher**, **NewPipe**, and **VLC**:

```bash
DEV=<FRAME_IP>:5555
adb -s "$DEV" shell mkdir -p /sdcard/Android/data/dev.imranr.obtainium/files/app_data
adb -s "$DEV" push obtainium/. /sdcard/Android/data/dev.imranr.obtainium/files/app_data/
```

Open Obtainium once to confirm all apps appear and enable background update checks.

---

## 4. Installing uBlock Origin in Firefox (Tapjacking Gotcha!)

Firefox sets `filterTouchesWhenObscured` on extension install confirmation dialogs, which **silently ignores taps** whenever `SSLauncher`'s floating navigation bar overlay is visible!

**Workaround:**
1. Temporarily stop `SSLauncher` while installing uBlock Origin:
   ```bash
   adb -s "$DEV" shell am force-stop com.vibecoding.frame159klauncher
   ```
2. Open Firefox → Menu → **Extensions** → install **uBlock Origin**.
3. Restart `SSLauncher`:
   ```bash
   adb -s "$DEV" shell am start -n com.vibecoding.frame159klauncher/com.vibecoding.aeezolauncher.MainActivity
   ```

*(Tip: Once uBlock Origin is installed on one frame, you can tar `/data/data/org.mozilla.firefox/{files/mozilla,shared_prefs}` and extract it onto additional frames with matching app UID/GID.)*

---

## 5. Sharing Photos, PDFs, Text, and YouTube Videos

- **Android Quick Share**: PictureFrame includes a native LAN Quick Share receiver (`rqs_lib`). Share photos (including Samsung/Pixel **Motion Photos**), PDFs, text notes, or **YouTube links** (which auto-open in NewPipe!) straight from any Android phone on the same Wi-Fi.
- **iOS Share Sheet**: Scan the corner QR code on the frame → open the **iPhone** tab in the built-in LAN Web Portal → set up the 1-action Apple Shortcut pointing to `http://<frame-name>.local:8080/api/ios-share?token=...`.
- **Google Drive Sync**: Paste any public Google Drive shared folder link into **Settings → Network → Google Drive Sync** (or via the Web Portal) for automatic exponential-backoff photo syncing.
- **Night Mode & Auto-Dim**: Under **Settings → Display**, configure **Night Mode (Warm Gamut)** (`Off` / `Auto` / `On`) for a hardware-accelerated ~2700K blue-light filter and **Dim at Night** for scheduled backlight dimming.
