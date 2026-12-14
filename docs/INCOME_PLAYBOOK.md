# Playbook Pendapatan Pertama — Real-Device Android QA

Tujuan: **order pertama dalam 7–14 hari**, bukan passive income instan. Agent
memproduksi bukti dan menyiapkan prospek; Anda memegang akun, harga, dan
komunikasi. Pendapatan datang dari jasa yang dikerjakan agent, bukan dari HP
yang “menghasilkan uang sendiri”.

## 0. Status verifikasi (2026-12-14)

| Item | Hasil | Bukti |
|---|---|---|
| Device | Xiaomi 220333QAG, Android 13, wireless ADB | `192.168.1.3:41711` |
| QA end-to-end | **PASS 5/5**, ~24s | `mobile-qa-agent run app.mihon` |
| Report QA | HTML + screenshot | `runs/qa_20261214_100938/report.html` |
| Self-test | **PASS 5/5** (browser, upwork, termux, files, freelancer) | `agent.py selftest` |
| Test suite | **27 passed** (unit + live device) | `venv/bin/python -m pytest -q` |
| Lead scan | 8 lead baru + draft outreach | `artifacts/leads_20261214_1011.md` |
| Sample jasa | HTML report valid (screenshot 720×1650) | `services/qa_smoke/sample/mihon_smoke/` |

Yang masih manual: publish gig Fiverr, kirim proposal Upwork (butuh Connects +
foto profil), dan login akun. Jangan bypass challenge apa pun.

## 1. Produk

**Real-device Android QA smoke test** di HP fisik Android 13 (Xiaomi), non-root,
wireless ADB. Bukan emulator.

Deliverable:

1. Report HTML: langkah, PASS/FAIL, screenshot.
2. Video layar 15–30 detik (opsional).
3. Scan logcat: crash/ANR.
4. Verdict 3 poin: layak rilis / perlu perbaikan + temuan utama.

Contoh: `services/qa_smoke/sample/` dan `site/index.html`.

## 2. Harga

| Paket | Isi | Harga launch | Setelah 3 testimonial |
|---|---|---|---|
| Smoke | 1 app, launch + render + scroll + crash scan, report | **$10** | $19 |
| Standard | Smoke + 3 flow kustom + video | **$25** | $39 |
| Regression | Standard + rerun setelah fix + perbandingan | **$45** | $69 |
| Monitoring | Regression mingguan selama 1 bulan | **$90** | $149 |

Harga launch rendah **hanya untuk 3 order pertama** untuk mendapatkan bukti dan
testimonial. Jangan menjual $10 selamanya.

## 3. Kanal dan pembagian kerja

| Kanal | Agent | Anda |
|---|---|---|
| **Upwork** | Scan lowongan via Chrome HP, skor, draft proposal | Login, kirim proposal, atur rate, interview |
| **Freelancer.com** | Scan API publik, skor, draft bid | Login, bid, nego |
| **Fiverr** | Siapkan sample & copy; baca halaman publik untuk riset harga | Buat gig, publish, balas chat, order |
| **Outreach langsung** | Cari sinyal “butuh tester”, draft pesan | Posting/DM dari akun Anda |
| **Job board** (RemoteOK, dll.) | Scan + skor | Lamar sebagai backstop, bukan kanal utama |

Catatan: Fiverr/Upwork bisa menampilkan bot challenge. **Jangan bypass.** Agent
berhenti dan menyerahkan halaman itu ke Anda. Aksi akun (login, pesan, bid,
publish) selalu manual.

## 4. Rencana 14 hari

### Hari 0 — persiapan (60–90 menit)

1. Isi portofolio publik di `config.yaml`:
   ```yaml
   income:
     leads:
       portfolio_url: "https://link-portofolio-anda"
   ```
2. Siapkan akun Fiverr + Upwork + Freelancer (manual), metode pembayaran.
3. Pastikan sample bisa dibuka: `services/qa_smoke/sample/mihon_smoke/report.html`.
4. Jalankan self-test:
   ```bash
   ./venv/bin/python agent.py selftest
   ```
   Semua PASS = HP, Chrome, Termux, unzip, dan sumber peluang siap.

### Hari 1 — publikasi (90 menit)

- Buat 2 gig Fiverr memakai copy di `services/qa_smoke/OFFER.md`:
  - “I will run a real Android device QA smoke test”
  - “I will test your Android app on a real phone and send a bug report”
- Paket: Basic $10, Standard $25, Premium $45.
- Upload 2 sample report + 1 video.
- Lengkapi profil Upwork/Freelancer dengan spesialisasi “Mobile QA / Android”.

### Hari 2–7 — mesin outreach (30–45 menit/hari)

Setiap hari:

1. Scan:
   ```bash
   ./venv/bin/python agent.py opps scan
   ./venv/bin/python agent.py leads export --limit 10
   ```
2. Pilih 3–5 lead teratas yang **Android/mobile**.
3. Kirim proposal personal (template di bawah). Jangan copy-paste massal.
4. Tandai lead:
   ```bash
   ./venv/bin/python agent.py leads mark <id> --status contacted
   ```
5. Follow-up setelah 48 jam, sekali saja.

Target: 5 proposal/hari × 7 hari = 35 sentuhan. Dengan reply rate 10–20% dan
close 2–5%, order pertama realistis di hari 7–14.

### Hari 7–14 — delivery dan upsell

- Order pertama: kerjakan sesuai SOP, kirim < 24 jam.
- Minta testimonial setelah client puas.
- Tawarkan Regression ($45) untuk rerun setelah fix.
- Naikkan harga setelah 3 testimonial.

## 5. SOP delivery (setelah order masuk)

1. **Anda** menerima APK/link test dan memastikan scope (1 app, 1 device,
   berapa flow).
2. **Anda** install APK (atau setujui agent):
   ```bash
   adb install app.apk
   # atau via agent dengan konfirmasi:
   ```
3. **Agent** jalankan:
   ```bash
   ./venv/bin/python agent.py workflow run client_qa --arg package=<package>
   ./venv/bin/python agent.py run qa.logcat --arg package=<package>
   ```
4. **Agent** hasilkan report + screenshot + video. **Anda** review 3 temuan
   terpenting.
5. **Anda** kirim report + ringkasan 3 poin + tawaran regression.
6. Simpan bukti di `runs/<timestamp>_workflow_run/`.

Jangan pernah menjanjikan “bebas bug”. Janjikan **bukti smoke test + temuan**.

## 6. Template proposal (Upwork/Freelancer)

> Hi {client} — I can run this on a **real Android 13 device** today, not an
> emulator.
>
> I’ll install your build, test launch/render/scroll/core flow, scan logcat for
> crashes/ANR, and send a report with screenshots and a 3-point go/no-go verdict
> within 24 hours.
>
> Sample report: {portfolio_url}
>
> If you share the APK or test link, I can start with a 15-minute smoke pass and
> tell you what breaks first. Happy to scope the exact flows before you hire.

Follow-up (48 jam):

> Quick follow-up — I can still fit a smoke pass today. If the build is ready,
> send the APK/test link and I’ll return the report within 24 hours.

## 7. KPI yang dipantau

| Metrik | Target awal |
|---|---|
| Proposal/hari | 5 |
| Reply rate | 10–20% |
| Order pertama | 7–14 hari |
| Delivery | < 24 jam |
| Testimonial | 1 dari 3 order pertama |
| Harga rata-rata | naik setelah 3 testimonial |

Semua lead + status tersimpan di `runs/agent.db`; lihat dengan
`agent.py leads list` dan `agent.py history`.

## 8. Aturan platform & etika

- Tidak ada auto-bid, spam, akun palsu, atau review palsu.
- Tidak ada scraping di balik login; agent hanya membaca halaman publik.
- Jangan bypass CAPTCHA/bot challenge; serahkan ke manusia.
- Jangan pakai akun client untuk hal di luar scope testing.
- Jangan publikasikan screenshot/data client tanpa izin.
- Hormati ToS Fiverr/Upwork/Freelancer. Kalau platform memblokir, berhenti.

## 9. Perintah harian

```bash
# riset peluang
./venv/bin/python agent.py opps scan
./venv/bin/python agent.py leads list --limit 10
./venv/bin/python agent.py leads export --limit 10

# cek satu halaman (mis. riset harga Fiverr)
./venv/bin/python agent.py web read "https://www.fiverr.com/search/gigs?query=android%20app%20testing" --chars 2000

# delivery QA
./venv/bin/python agent.py workflow run client_qa --arg package=<package>
./venv/bin/python agent.py run qa.logcat --arg package=<package>

# bukti
./venv/bin/python agent.py history --limit 5
```
