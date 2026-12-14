# Future Ideas — Setelah MVP Menghasilkan

Dokumen ini menampung ide-ide besar yang **sengaja ditunda**. Fokus saat ini:
QA smoke test real-device sebagai jasa pertama, lalu portfolio `mobile-qa-agent`.
Sebuah ide baru boleh dieksekusi hanya jika sudah ada bukti permintaan
(order/testimonial) atau MVP QA sudah stabil.

## Aturan Gerbang (Gate)

1. **MVP dulu** — QA smoke test stabil, report HTML, minimal 3 order/testimonial.
2. **Satu ide per siklus** — jangan buka dua kanal/ide baru bersamaan.
3. **Manusia tetap di akun** — login, OTP, pembayaran, bid, publish gig manual.
4. **Tidak menembus proteksi** — CAPTCHA/PerimeterX/Cloudflare = berhenti, serahkan
   ke manusia. Ide "anti-bot resilience" berarti deteksi + fallback yang sah,
   bukan bypass.
5. **Ukur hasil** — setiap ide harus punya metrik (lead, order, jam hemat).

## Kandidat Ide (Prioritas)

### P1 — Setelah 3 order QA

| Ide | Nilai | Batasan |
|---|---|---|
| **Regression monitoring berlangganan** | Rerun QA mingguan, bandingkan hasil, laporan tren | Butuh device stabil + jadwal |
| **Visual regression pack** | Screenshot diff antar build | Butuh baseline per app |
| **Bug report otomatis** | Report siap tempel ke GitHub/Jira/Linear | Kanal bug tracker masih manual |
| **QA landing page publik** | Portfolio + sample report + harga | Hosting statis, tanpa backend |

### P2 — Setelah portfolio QA terbukti

| Ide | Nilai | Batasan |
|---|---|---|
| **Multi-platform research adapters** | Freelancer API + Upwork/Chrome + job board dalam satu skor | Read-only; tanpa login otomatis |
| **Opportunity scoring v2** | Bobot skill, budget, umur posting, sinyal "butuh cepat" | Validasi dengan order nyata |
| **Session/auth engine** | Reuse sesi login manual di Chrome HP | Hanya sesi yang dibuat manusia; tanpa simpan password |
| **Extraction pipeline** | Normalisasi job posting → skill, budget, deadline | Jaga kualitas data |
| **Outreach drafting** | Draft proposal per lead, human edit & kirim | Tidak auto-send |
| **Competitive intel dashboard** | Harga & positioning freelancer lain | Data publik saja |

### P3 — Eksperimen (butuh data & waktu)

| Ide | Nilai | Risiko |
|---|---|---|
| **Trend prediction** | Prediksi niche QA yang naik | Butuh data historis panjang |
| **Creator/content gap finder** | Ide konten dari gap topik | Di luar QA, fokus melebar |
| **Repurposing pipeline** | Report → post/case study | Konten harus akurat |
| **Research-agent marketplace** | Jual agent riset ke klien | Kompleksitas support tinggi |
| **SaaS multi-tenant** | Dashboard, auth, billing | Butuh tim & modal |

## Ide Teknis untuk mobile-qa-agent

- Device pool paralel (2–3 HP) dengan antrean job.
- Checkpoint resume lintas proses (SQLite/Postgres, bukan MemorySaver).
- App profile per package (activity, flow, selector) agar plan makin akurat.
- Self-healing selector saat UI berubah; simpan selector cache.
- LLM planner/verifier opsional per run (`--planner llm`) dengan biaya terkontrol.
- Video bukti otomatis (screenrecord) + thumbnail di report.
- GitHub App: PR → test plan → run → status check + komentar.
- Flakiness detector sudah ada; tambahkan auto-quarantine + tren.
- Dukungan cloud device (BrowserStack/AWS/Firebase) untuk skala.
- REST API + webhook sudah ada; tambahkan auth token & rate limit.

## Ide Monetisasi Lain (di luar QA)

- Jasa riset peluang freelance (lead list + skor + draft outreach).
- Audit "kesiapan rilis" app Android (checklist + bukti).
- Paket QA + perbaikan bug sederhana (kerja sama developer).
- Kelas/case study: "AI agent QA di HP nyata".

## Yang Secara Sadar Tidak Akan Diotomasi

- Login/OTP/password, transfer, pembayaran.
- Bypass CAPTCHA/anti-bot.
- Auto-bid/auto-order di platform yang melarang.
- Spam DM massal.

## Cara Menambah Ide

Tambahkan baris ke tabel dengan: ide, nilai, batasan, dan **gate** yang harus
lolos. Setelah itu update `docs/INCOME_PLAYBOOK.md` bila memengaruhi rencana
pendapatan. Jangan menulis kode untuk ide baru sebelum gate terpenuhi.
