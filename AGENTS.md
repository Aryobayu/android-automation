# AGENTS.md — Project-Specific Rules untuk Android Automation

> Berkas ini berisi aturan khusus proyek yang berlaku di direktori `/home/itachi/android-automation/`. Digabungkan dengan AGENTS.md global di `~/.config/opencode/AGENTS.md`.

---

## 1. Konfigurasi Perangkat Khusus Proyek

| Item | Konfigurasi |
|------|-------------|
| Perangkat target | Redmi 10C (fog), Android 13, API 33, Snapdragon 680, 4GB RAM |
| Koneksi ADB | `192.168.1.3:41711` (port dapat berubah, selalu cek ulang dengan `adb devices`) |
| Port WebSocket | `8765` (host) ↔ `8765` (device, via reverse tunnel) |
| Port Chrome CDP | `9222` (untuk web scraping real-time via CDP) |
| Direktori agent di device | `/data/local/tmp/ai-agent/` |
| File konfigurasi utama | `config.yaml` |
| Script deploy | `scripts/deploy.sh`, `scripts/tunnel.sh`, `scripts/start_agent.sh` |

---

## 2. Keterbatasan Teknis yang Wajib Diperlakukan

| Batasan | Penanganan |
|---------|------------|
| **Chrome mobile tidak support extension** | Gunakan CDP (Chrome DevTools Protocol) via `adb forward tcp:9222 localabstract:chrome_devtools_remote` |
| **Termux `RUN_COMMAND` intent butuh permission** | Set `allow-external-apps = true` di `~/.termux/termux.properties` dan restart Termux |
| **Wireless ADB port sering berubah** | Selalu cek `adb devices` sebelum operasi. Update `config.yaml` field `device.serial` jika port berubah |
| **ZArchiver tidak support intent `VIEW` penuh** | Gunakan `/system/bin/unzip` atau `tar` via Termux untuk ekstraksi terpercaya |
| **Chrome background = tab frozen** | Selalu bawa Chrome ke foreground sebelum CDP: `monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1` |
| **Upwork/Fiverr/LinkedIn proteksi bot (Cloudflare/PerimeterX)** | Jangan bypass. Serahkan ke manusia. Agent hanya riset read-only. |

---

## 3. Skill Chrome Advanced yang Tersedia

| Skill | Deskripsi | Contoh Penggunaan |
|-------|-----------|-------------------|
| `chrome.navigate` | Buka URL & ambil konten | `--arg url=https://example.com --arg max_chars=5000` |
| `chrome.search` | Cari di DuckDuckGo | `--arg query="android qa testing" --arg num_results=5` |
| `chrome.extract` | Ekstrak data (CSS selector, tabel, JSON-LD) | `--arg url=... --arg mode=links` |
| `chrome.screenshot` | Screenshot full-page/viewport | `--arg url=... --arg path=shots/page.png` |
| `chrome.research` | Riset multi-step: cari → ekstrak → sintetis | `--arg topic="android qa trends" --arg depth=2 --arg sources=5` |
| `chrome.jobs` | Cari & kurasi peluang kerja (Upwork/Freelancer/LinkedIn via DDG) | `--arg keywords='["android qa"]' --arg platforms='["upwork","freelancer"]'` |
| `chrome.session` | Simpan/muat sesi Chrome (cookies + localStorage) | `--arg action=save --arg path=sessions/login.json` |
| `chrome.pdf` | Simpan halaman sebagai PDF | `--arg url=... --arg path=shots/page.pdf` |

---

## 4. Alur Kerja Standar Proyek Ini

```
1. CEK KONEKSI
   └─ adb devices → pastikan device terhubung (port 41711)

2. CEK CHROME CDP
   └─ adb forward tcp:9222 localabstract:chrome_devtools_remote
   └─ Pastikan Chrome di foreground (buka via monkey intent)

3. JALANKAN SKILL
   └─ python agent.py run chrome.search --arg query="topik"
   └─ python agent.py run chrome.jobs --arg keywords='["android qa"]'

4. VERIFIKASI HASIL
   └─ Cek report HTML di runs/*/report.html
   └─ Cek screenshot di runs/*/screenshots/
   └─ Cek JSON output untuk data terstruktur

5. DOKUMENTASIKAN
   └─ Simpan bukti ke docs/ atau logs/
```

---

## 5. Aturan Khusus Testing & Verifikasi

| Fase | Checklist Wajib |
|------|-----------------|
| **Pre-flight** | `adb devices`, `adb forward --list`, `adb shell pm list packages \| grep chrome` |
| **Chrome CDP** | `curl http://localhost:9222/json/version` → harus return JSON |
| **Termux** | `adb shell am start -n com.termux/.app.TermuxActivity` → cek `RUN_COMMAND` permission |
| **Skill Chrome** | Test `chrome.navigate` ke `https://example.com` → harus return HTML/text |
| **Job Search** | Test `chrome.jobs` dengan keyword sederhana → harus return list jobs |
| **Post-test** | Cek `runs/*/report.html` ada screenshot, Cek JSON output valid |

---

## 6. Struktur Direkotri Proyek

```
/home/itachi/android-automation/
├── agent.py                    # CLI utama
├── config.yaml                 # Konfigurasi utama (device, browser, safety, dll)
├── modules/
│   ├── browser.py              # Chrome CDP client
│   ├── chrome_advanced.py      # Advanced Chrome automation
│   ├── device.py               # ADB device wrapper
│   ├── perception.py           # UI hierarchy parsing
│   ├── actions.py              # High-level UI actions
│   ├── skills/
│   │   ├── chrome_advanced.py  # Skill wrapper untuk chrome advanced
│   │   ├── qa.py               # QA smoke test skills
│   │   └── ...                 # Skills lain
│   └── ...                     # Modul lain
├── scripts/                    # Deploy & utility scripts
├── runs/                       # Output runs (report.html, JSON, screenshots)
├── logs/                       # Log files
├── tests/                      # Test files
└── docs/                       # Dokumentasi
```

---

## 7. Aturan Keamanan & Etika

| Larangan | Alasan |
|----------|--------|
| ❌ Bypass CAPTCHA/Cloudflare/PerimeterX | Melanggar ToS, risiko legal |
| ❌ Auto-login/OTP/password | Keamanan akun user |
| ❌ Auto-bid/apply/order di platform freelance | Kebijakan platform, risiko banned |
| ❌ Simpan kredensial di kode/config | Keamanan data |
| ❌ Scraping agresif (rate limit) | Bisa diblokir IP/akun |

**Yang Diizinkan:**
- ✅ Riset read-only (search, extract, analyze)
- ✅ Screenshot untuk dokumentasi
- ✅ Simpan sesi Chrome (cookies) dengan izin user
- ✅ Riset peluang kerja read-only → draft proposal → user kirim manual

---

## 8. Troubleshooting Cepat

| Masalah | Solusi |
|---------|--------|
| `adb devices` kosong | `adb kill-server && adb start-server && adb connect 192.168.1.3:41711` |
| Chrome CDP timeout | `adb shell monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1` lalu tunggu 3 detik |
| Port 9222 konflik | `adb forward --remove tcp:9222 && adb forward tcp:9222 localabstract:chrome_devtools_remote` |
| Termux `RUN_COMMAND` denied | Cek `~/.termux/termux.properties` → `allow-external-apps = true` → restart Termux |
| `SyntaxError: missing )` di evaluate | Gunakan string concatenation JS, hindari triple-quote Python untuk JS kompleks |

---

## 9. Referensi Cepat Command

```bash
# Cek device
adb devices

# Forward CDP
adb forward tcp:9222 localabstract:chrome_devtools_remote

# Forward WebSocket (orchestrator)
adb reverse tcp:8765 tcp:8765

# Buka Chrome
adb shell monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1

# Cek CDP
curl http://localhost:9222/json/version

# Jalankan skill
cd /home/itachi/android-automation
/home/itachi/android-automation/venv/bin/python agent.py run chrome.search --arg query="android qa" --arg num_results=5

# Lihat report
ls -la runs/
cat runs/*/result.json | jq .
```

---

## 10. Penutup

Setiap operasi di proyek ini harus mengikuti:
1. **Cek koneksi → 2. Verifikasi Chrome CDP → 3. Jalankan skill → 4. Verifikasi hasil → 5. Dokumentasikan**

Setiap perubahan pada sistem harus diuji end-to-end sebelum dianggap selesai.