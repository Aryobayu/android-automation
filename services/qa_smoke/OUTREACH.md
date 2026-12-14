# Outreach & Sales — Real-Device QA

Tujuan: order pertama dalam 7 hari. Agent mengerjakan testing; Anda menjual
dan mengirim hasil.

## Di mana mencari client

| Tempat | Cara |
|---|---|
| **Fiverr** | Buat gig "I will test your Android app on a real device". Harga launch $10. |
| **Fastwork.id** | Kategori QA/testing; pasang jasa "Tes Aplikasi Android di HP Asli". |
| **Upwork** | Apply ke job "mobile app testing", "QA tester Android", budget $10–50. |
| **Reddit** | r/androiddev, r/indiehackers, r/AppDevelopment — baca aturan self-promo. |
| **Discord/Slack** | Komunitas indie dev, Flutter Indonesia, Android Dev Indonesia. |
| **LinkedIn** | Cari "indie Android developer", kirim pesan singkat + sample report. |
| **Play Store** | App baru dengan review sedikit → tawarkan smoke test gratis/diskonto. |

## Template pesan (EN)

> Hi [name] — I tested [app name] on a real Android 13 device and found a few
> things worth checking before your next release. Here's a sample report:
> [link]. I offer a 15-minute automated smoke test (launch, UI render, scroll,
> crash/ANR scan) with screenshots + video for $10. Want me to run it on your
> app?

## Template pesan (ID)

> Halo [nama], saya coba jalankan [nama app] di HP Android 13 asli dan ada
> beberapa hal yang perlu dicek sebelum rilis berikutnya. Ini contoh report-nya:
> [link]. Saya buka jasa smoke test otomatis 15 menit (launch, render UI,
> scroll, cek crash/ANR) + screenshot & video, mulai Rp150 ribu. Mau saya
> tes app Anda?

## Aturan penting

- Jangan spam. Kirim hanya ke orang yang relevan, maksimal 10–20 pesan/hari.
- Jangan klaim "menemukan bug" tanpa bukti. Kirim temuan apa adanya.
- Jangan minta kredensial. Gunakan akun test dari client.
- Jangan publikasikan screenshot app client tanpa izin.
- Hormati aturan komunitas (banyak yang melarang self-promo langsung).

## Checklist order pertama

1. Client kirim APK / link Play Store + akun test.
2. `adb install app.apk`
3. `python agent.py run qa.smoke --arg package=<package>`
4. Buka `runs/<run>/report.html`, cek screenshot dan verdict.
5. Rekam video singkat jika paket Standard/Premium:
   `python agent.py run system.record --arg seconds=15`
6. Kirim report + video + ringkasan 3 poin.
7. Minta review jika client puas.

## Target realistis

| Minggu | Target |
|---|---|
| 1 | 1 order $10 (review pertama) |
| 2–3 | 3–5 order $10–25 |
| 4 | Naikkan harga ke $25–45, minta testimonial |

Pendapatan pertama bukan dari HP "menghasilkan uang sendiri", tapi dari jasa
yang dikerjakan agent. Itu jalur legal dan bisa diulang.
