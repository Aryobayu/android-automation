# Jasa Real-Device QA Smoke Test (Android)

Paket jasa berbasis agent ini. Cocok untuk developer indie, tim kecil, atau
siapa pun yang butuh bukti app-nya jalan di HP Android nyata.

## Deliverable

1. **Report HTML** berisi langkah test, status PASS/FAIL, dan bukti screenshot.
2. **Video layar** (opsional) saat app dibuka dan di-scroll.
3. **Crash/ANR scan** dari logcat.
4. **Verdict** singkat: layak rilis / perlu perbaikan + catatan masalah.
5. **Flow kustom** (paket Standard+) lewat workflow YAML yang bisa dijalankan
   ulang dan punya checkpoint.

Contoh hasil (bisa dibuka langsung):
- `sample/mihon_smoke/report.html` — smoke test app open-source Mihon (PASS)
- `sample/fdroid_smoke/report.html` — smoke test F-Droid (PASS)
- `sample/showcase.mp4` — video agent mengoperasikan HP (kalkulator + Setelan)
- `sample/README.md` — petunjuk membuka sample dan membuat sample baru

## Paket & harga awal

| Paket | Isi | Harga launch |
|---|---|---|
| **Smoke** | 1 app, 1 device, launch + render + swipe + crash scan, report HTML | **$10** |
| **Standard** | Smoke + 3 flow kustom (login, navigasi, form) + video | **$25** |
| **Regression** | Standard + rerun setelah fix + perbandingan hasil | **$45** |
| **Monitoring** | Regression mingguan selama 1 bulan | **$90** |

Harga launch hanya untuk 3 order pertama. Naikkan setelah 3 testimonial
(Smoke $19, Standard $39, Regression $69, Monitoring $149).

## Yang TIDAK termasuk

- Test di banyak device / iOS.
- Load test, security test, penetration test.
- Otomatisasi akun banking/e-wallet, OTP, pembayaran.
- Jaminan bug-free.

## Alur kerja

1. Client kirim APK (atau link Play Store + akun test).
2. Anda install APK ke HP: `adb install app.apk`.
3. Jalankan: `python agent.py run qa.smoke --arg package=<package>`.
4. Review `runs/<run>/report.html` + screenshot.
5. Kirim report + video ke client.
6. Jika client minta flow spesifik, tambah skill atau jalankan manual lewat
   `agent.py`.

Butuh bukti tambahan? Agent juga bisa membaca halaman publik lewat Chrome HP
(`agent.py web read <url>`), menjalankan perintah di Termux
(`agent.py termux run "<cmd>"`), dan mengekstrak zip di device
(`agent.py files extract bundle.zip`). Semua langkah tercatat di report run.

## Pembagian kerja

- **Agent:** install bila disetujui, jalankan QA, baca logcat, screenshot,
  video, report, unzip, Termux, riset peluang publik.
- **Anda:** pegang akun, harga, login, kirim proposal/pesan, dan keputusan
  final. Fiverr tetap manual karena bot challenge.

Detail lengkap: `docs/DELEGATION.md` dan `docs/INCOME_PLAYBOOK.md`.

## Copy gig (English)

**Title:** I will test your Android app on a real device and send a QA report

**Description:**
> I run your Android app on a real Android 13 device (Xiaomi, 720×1650,
> non-root) and deliver a clear QA report with screenshots, a screen recording,
> and crash logs. You get: launch check, UI render check, scroll/interaction
> check, crash/ANR scan, and a PASS/FAIL verdict. Fast turnaround, honest
> findings, no fluff. Send your APK or Play Store link to start.

**Tags:** android app testing, qa testing, mobile app test, real device,
smoke test, bug report

## Copy gig (Indonesia)

**Judul:** Saya akan tes aplikasi Android Anda di HP asli + laporan QA

**Deskripsi:**
> Saya menjalankan aplikasi Android Anda di HP asli Android 13 (Xiaomi,
> 720×1650, non-root), lalu mengirim laporan QA berisi screenshot, rekaman
> layar, dan log crash. Yang dicek: app terbuka, UI ter-render, interaksi
> scroll, crash/ANR, plus verdict PASS/FAIL. Cepat, jujur, tanpa basa-basi.
> Kirim APK atau link Play Store untuk mulai.

## Langkah 7 hari pertama

1. Hari 1: rapikan sample report (`services/qa_smoke/sample/`), siapkan 2–3
   screenshot hasil agent.
2. Hari 2: buat gig Fiverr/Fastwork dengan harga launch $10.
3. Hari 3–5: kirim 10–20 proposal ke project "app testing" kecil.
4. Hari 6: kerjakan order pertama, kirim report + video.
5. Hari 7: minta review, naikkan harga bertahap.

## Catatan penting

- Jangan pernah minta atau menyimpan kredensial client.
- Gunakan akun test yang disediakan client; jangan pakai akun pribadi.
- Simpan bukti kerja di folder run masing-masing.
- Hormati privasi: jangan publikasikan screenshot app client tanpa izin.
