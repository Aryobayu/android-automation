# Sample Report — Real-Device QA

Folder ini berisi contoh hasil kerja agent yang bisa dipakai sebagai portofolio
saat menawarkan jasa QA. Semua data berasal dari aplikasi open-source; tidak ada
data client.

## Isi

| File | Keterangan |
|---|---|
| `mihon_smoke/report.html` | Smoke test Mihon (launch, render, swipe, crash scan) — PASS |
| `fdroid_smoke/report.html` | Smoke test F-Droid — PASS |
| `showcase.mp4` | Video 22 detik: agent membuka kalkulator, menghitung 7×8, lalu tur Setelan |

Setiap report punya `result.json` dan folder `screenshots/` berisi bukti
langkah-langkahnya.

## Cara membuka

```bash
xdg-open services/qa_smoke/sample/mihon_smoke/report.html
xdg-open services/qa_smoke/sample/showcase.mp4
```

Atau buka `site/index.html` di browser untuk melihat semuanya dalam satu
halaman portofolio.

## Cara membuat sample baru

```bash
# Smoke test app apa pun
./venv/bin/python agent.py run qa.smoke --arg package=<package>

# Workflow lengkap dengan checkpoint
./venv/bin/python agent.py workflow run client_qa --arg package=<package>

# Video demo
./venv/bin/python agent.py run demo.reel
```

Report baru muncul di `runs/<timestamp>_<skill>/`. Salin folder report ke
`services/qa_smoke/sample/` setelah direview.

## Catatan privasi

- Jangan publikasikan screenshot app client tanpa izin tertulis.
- Jangan sertakan akun test, token, atau data pribadi di report.
- Untuk app yang punya data sensitif, gunakan akun demo khusus dan blur bagian
  yang tidak perlu.
