# Batas Delegasi — Agent vs Manusia

Prinsip: **agent mengerjakan hal yang bisa diverifikasi dan reversibel.** Manusia
memegang identitas, uang, persetujuan, dan komunikasi keluar. Agent tidak boleh
mengambil alih akun, pembayaran, atau keputusan harga.

## 1. Agent boleh jalan sendiri

| Area | Contoh | Bukti |
|---|---|---|
| Riset publik | Baca Upwork/Freelancer/job board lewat Chrome atau API publik | `runs/*_opps_scan/`, `artifacts/opportunities.md` |
| Lead | Skor relevansi, simpan ke SQLite, buat draft outreach | `agent.py leads list/export` |
| QA app | Launch, render, scroll, crash/ANR scan, screenshot, video | `report.html`, `result.json`, `screenshots/` |
| Workflow | `client_qa`, `device_nightly`, `navigate_settings` | checkpoint + resume |
| File | Push/pull, unzip di `/sdcard`, buka ZArchiver | `files.extract`, `files.zarchiver` |
| Termux | Perintah shell aman di dalam HP | `termux.run` (denylist aktif) |
| Laporan | Report HTML/JSON, riwayat run | `runs/`, `history` |
| Jadwal | Health check, scan peluang | `deeps-agent.service` |

Agent **tidak** mengirim pesan, melamar, membeli, atau mengubah akun.

## 2. Wajib konfirmasi manusia — setiap kejadian

| Tindakan | Kenapa | Cara |
|---|---|---|
| Install/uninstall APK | Mengubah device & trust | `--yes` eksplisit |
| Grant permission / ubah setelan | Dampak privasi & keamanan | Manusia di HP/ADB |
| Login, 2FA, accept ToS | Identitas & kontrak | Manusia |
| Kirim proposal/pesan, bid, set harga | Reputasi & uang | Manusia review draft lalu kirim |
| Publish gig / ubah profil | Akun publik | Manusia |
| Pakai akun test client | Kredensial & data | Manusia |
| Pembayaran, invoice, refund, kontrak | Uang | Manusia |

## 3. Tidak pernah didelegasikan

- Aplikasi finansial/e-wallet, OTP, password, transfer, pembayaran.
- Auto-bid, spam massal, akun palsu, review palsu, click fraud.
- Bypass CAPTCHA/bot challenge, scraping di balik login.
- Publikasi screenshot/data client tanpa izin tertulis.
- Menyimpan kredensial client di repo, log, atau report.

## 4. Pemicu handoff (agent berhenti, bukan mencoba akal-akalan)

Agent harus berhenti dan menyerahkan ke manusia jika:

1. Muncul CAPTCHA, “Just a moment”, login wall, atau 2FA.
2. Diminta password, OTP, kode verifikasi, atau data pembayaran.
3. Scope/price ambigu atau client minta hal di luar QA.
4. Device offline setelah 2 percobaan reconnect.
5. Aksi destruktif (`uninstall`, `clear_data`, hapus file) tanpa `--yes`.
6. Client mengirim data pribadi yang tidak perlu untuk testing.

Format handoff yang dipakai agent:

```
BLOCKED: <apa yang menghalangi>
BUKTI: <URL / screenshot / log>
OPSI: 1) ... 2) ...
REKOMENDASI: ...
BUTUH: <keputusan manusia>
```

## 5. Kontrak kerja singkat

- Agent menghasilkan **bukti**, manusia menghasilkan **kesepakatan**.
- Draft pesan boleh dibuat agent; **yang menekan Send adalah manusia**.
- Report client hanya berisi data yang diperlukan untuk QA.
- Semua bukti tersimpan lokal; tidak ada upload otomatis.
