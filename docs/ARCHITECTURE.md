# Arsitektur — Deeps Phone Agent v0.4

Visi: agent yang **melihat → memutuskan → bertindak → memverifikasi → melapor**
di HP Android nyata lewat wireless ADB, tanpa root, dengan pagar keselamatan.

Fokus v0.4: menambah tiga jalur baru yang terverifikasi di device — Chrome
lewat CDP, Termux, dan file/unzip — plus riset peluang yang menghasilkan lead
nyata. LLM planner dan vision belum diaktifkan; keduanya roadmap, bukan klaim.

## Diagram lapisan

```
┌──────────────────────────────────────────────────────────────────┐
│ ORCHESTRATOR                                                     │
│ CLI · scheduler · workflow engine · goal runtime                 │
└───────────────┬──────────────────────────────────────────────────┘
                │
┌───────────────▼───────────────┐   ┌──────────────────────────────┐
│ SKILLS (26)                   │   │ WORKFLOW (YAML)              │
│ system, apps, demo, qa,       │   │ action + skill               │
│ flow, workflow, agent, income,│   │ retry · checkpoint · resume  │
│ web, files, termux, opps,     │   │                              │
│ selftest                      │   │                              │
└───────────────┬───────────────┘   └───────────────┬──────────────┘
                │                                   │
┌───────────────▼───────────────────────────────────▼──────────────┐
│ RUNTIME / FLOW DSL                                               │
│ observe → decide → act → verify                                  │
│ tap_find · dismiss_dialogs · wait_stable · assert · scroll       │
└───────────────┬──────────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────┐
│ ACTIONS + PERCEPTION + SAFETY                                    │
│ tap/swipe/type/press · UI XML → elemen · blocklist teks/package  │
│ URL policy · shell denylist · konfirmasi aksi berisiko           │
└───────────────┬──────────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────┐
│ CONNECTION MANAGER + DEVICE LAYER                                │
│ reconnect · file lock · preflight                                │
│ uiautomator2 + adb wireless · screenshot · screenrecord · health │
│ Chrome CDP (tcp:9222) · Termux (UI+script) · unzip/ZArchiver     │
└───────────────┬──────────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────┐
│ MEMORY (SQLite) + REPORT                                         │
│ runs · steps · leads · selectors · checkpoint · kv               │
│ report.html · result.json · screenshots · artifacts              │
└───────────────┬──────────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────┐
│ ANDROID PHONE (Xiaomi 220333QAG, Android 13, non-root)           │
└──────────────────────────────────────────────────────────────────┘
```

## Tanggung jawab modul

| Modul | Tanggung jawab |
|---|---|
| `agent.py` | CLI, router `ask`, scheduler, rekam run ke SQLite |
| `modules/config.py` | merge default + validasi `config.yaml` |
| `modules/errors.py` | taxonomy: transient vs fatal |
| `modules/logging.py` | JSONL log + console |
| `modules/connection.py` | reconnect, device lock, preflight |
| `modules/device.py` | ADB/uiautomator2, health, app lifecycle, record |
| `modules/perception.py` | UI hierarchy → elemen terstruktur |
| `modules/actions.py` | aksi UI + safety check |
| `modules/safety.py` | blocklist package/teks, aksi berisiko |
| `modules/flow.py` | DSL aksi + `tap_find`, `dismiss_dialogs`, `wait_stable` |
| `modules/workflow.py` | workflow YAML, retry, checkpoint, resume |
| `modules/runtime.py` | goal navigasi otonom (rule-based) |
| `modules/memory.py` | SQLite: runs, steps, leads, selector, kv |
| `modules/income.py` | fetch + skor lead + draft outreach |
| `modules/browser.py` | Chrome HP via CDP: navigate, text, links, screenshot, challenge |
| `modules/files.py` | unzip device/host, push/pull, ZArchiver, install APK |
| `modules/termux.py` | render script, launch Termux, ketik, baca status/output |
| `modules/opportunities.py` | Freelancer API + Upwork CDP, skor, simpan SQLite |
| `modules/report.py` | report HTML/JSON + bukti |
| `modules/skills/*` | skill terdaftar + wrapper workflow/income/web/device/opps |

## Tiga jalur eksekusi

### 1. Skill tunggal

`agent.py run qa.smoke --arg package=app.mihon`

Satu fungsi skill menerima `SkillContext` (device, actions, perception, cfg,
args, report, run_dir), mengeksekusi langkah, menulis step PASS/FAIL, lalu
menghasilkan `report.html` + `result.json`. Cocok untuk tugas pendek.

### 2. Workflow YAML

`agent.py workflow run client_qa --arg package=app.mihon`

Workflow adalah daftar langkah. Tiap langkah boleh `action:` (DSL) atau
`skill:`. Fitur:

- **Retry** per langkah (`attempts`, `delay`, `backoff`), hanya untuk error
  yang retryable.
- **on_failure**: `abort` (default) atau `continue`.
- **max_seconds** per workflow.
- **Checkpoint** di SQLite setelah tiap langkah PASS.
- **Resume** (`--resume`): langkah PASS dilewati, state `RUNNING` dilanjutkan.
- **Report**: semua langkah + screenshot kegagalan.

Status checkpoint:

| Status | Arti |
|---|---|
| `RUNNING` | masih jalan / gagal sementara, bisa di-resume |
| `DONE` | selesai PASS |
| `ABORTED` | gagal fatal (safety/invalid), tidak di-resume |

### 3. Goal runtime

`agent.py goal "Tentang ponsel" --app setelan --success "Info dasar"`

Loop rule-based:

1. Observe: dump UI hierarchy.
2. Cek kondisi sukses (kalau ada).
3. Cari target (text/desc/resource-id), exact lalu contains.
4. Kalau target ada → tap → tunggu → verifikasi.
5. Kalau ada dialog aman → tutup.
6. Kalau belum → scroll (dibatasi).
7. Back hanya jika masih di app yang sama (opsional, default 0).
8. Gagal → screenshot + daftar teks yang terlihat.

Ini yang membuat agent bisa menangani app tanpa flow manual. Batasnya jelas:
target harus punya label teks/desc/id. App canvas/game butuh vision (roadmap).

## Jalur device tambahan (v0.4)

### Chrome via CDP

`adb forward tcp:9222 localabstract:chrome_devtools_remote` lalu WebSocket ke
target page. Dipakai oleh `web.*` dan `opps.scan` untuk membaca halaman publik.

- Chrome **wajib foreground**; tab background dibekukan Android dan CDP akan
  menggantung. `ensure_connection()` membawa Chrome ke depan dan mengaktifkan
  tab sebelum bicara.
- `suppress_origin=True` wajib, kalau tidak handshake dibalas 403.
- `detect_challenge()` mendeteksi "Just a moment"/Cloudflare/PerimeterX dan
  membuat langkah FAIL, bukan mencoba bypass. Fiverr memang menantang; riset
  Fiverr diserahkan ke manusia.
- Hanya `http/https`; `file:`, `javascript:`, domain login/finansial diblokir.

### Termux

RUN_COMMAND intent diblokir karena permission tidak diberikan, jadi jalurnya:

1. Tulis script bash + path output/status ke `/sdcard/agent/termux/`.
2. Buka `com.termux/.app.TermuxActivity`, tap terminal, ketik
   `bash <script>`, tekan Enter.
3. Poll file status (`$?`) sampai timeout, lalu baca output dan bersihkan ANSI.

Tidak butuh root. Perintah tetap melewati shell denylist yang sama.

### File & ZArchiver

`files.extract` memilih `/system/bin/unzip` di device bila ada; kalau gagal,
fallback ke `zipfile` Python di host lalu push hasilnya. Tujuan wajib di
`/sdcard/` atau `/storage/emulated/0/`. ZArchiver dipakai untuk inspeksi visual
(`files.zarchiver`), bukan mesin ekstraksi utama supaya deterministik.

## Riset peluang

`opps.scan` menggabungkan dua sumber:

| Sumber | Cara | Catatan |
|---|---|---|
| Freelancer | API publik `projects/0.1` | stabil, tanpa login |
| Upwork | Chrome HP + CDP, halaman search publik | Cloudflare menolak curl PC |

Lead hanya diterima bila **judul** mengandung sinyal testing (qa, test, bug,
smoke, regression, usability, ...). Skor memakai `score_lead` yang sudah ada
plus bonus sumber. URL Upwork dinormalisasi ke job ID `_~<id>` supaya lowongan
yang sama tidak tercatat berkali-kali. Hasil masuk tabel `leads` dan diekspor
ke `artifacts/opportunities.md` untuk outreach manual.

## Data model SQLite (`runs/agent.db`)

| Tabel | Isi |
|---|---|
| `runs` | satu baris per run skill/workflow: status, waktu, device, meta |
| `steps` | langkah per run: status, detail, durasi, evidence |
| `leads` | lead QA: source, title, url, tags, score, status, notes |
| `selectors` | cache selector per app + success/fail count |
| `kv` | checkpoint workflow + state daemon |

## Error & retry

`AgentError` adalah base. Yang dianggap transient: `DeviceOffline`,
`ActionTimeout`, `TransientError`. `SafetyViolation`, `WorkflowError`,
`ConfigError` tidak boleh di-retry. Error lain (mis. UI element tidak muncul)
di-retry hanya jika langkah punya kebijakan retry.

Kegagalan langkah workflow:

- `abort` → `WorkflowAborted`, checkpoint `RUNNING` kalau error retryable,
  `ABORTED` kalau fatal.
- `continue` → step FAIL dicatat, workflow lanjut, status akhir FAIL.

## Safety

- Blocklist package finansial/kredensial.
- Blocklist pola teks (transfer, OTP, password, PIN).
- Aksi `install`, `uninstall`, `clear_data` butuh konfirmasi.
- Runtime hanya menutup dialog dari whitelist label aman.
- Tidak ada auto-posting, auto-transfer, atau auto-hire.
- Semua bukti tersimpan lokal.

## Status implementasi

| Layer | Status | Bukti |
|---|---|---|
| Koneksi wireless + reconnect | ✅ | `doctor`, `preflight`, pytest live |
| Perception + actions + safety | ✅ | kalkulator, Setelan, unit test safety |
| Skills | ✅ | 26 skill terdaftar |
| Workflow + checkpoint/resume | ✅ | `client_qa` PASS, gagal→resume PASS |
| Runtime goal | ✅ | "Tentang ponsel" + verifikasi "Info dasar" |
| Memory SQLite | ✅ | runs/steps/leads/checkpoint |
| Lead scan | ✅ | 137 lowongan → 2 lead relevan |
| Chrome CDP | ✅ | example.com, Upwork 21 lowongan |
| Termux | ✅ | `halo-termux` + `uname -s` → Linux |
| Unzip device | ✅ | zip 2 file → `/sdcard/agent/files/...` |
| Riset peluang | ✅ | 90 dipindai → 15 lead baru |
| Self-test | ✅ | `selftest` 5 PASS / 0 FAIL |
| Report HTML/JSON | ✅ | setiap run |
| Scheduler | ✅ | systemd user service aktif |
| Test suite | ✅ | 27 passed (19 unit + 8 live) |
| LLM planner | ⛔ | roadmap |
| Vision/OCR fallback | ⛔ | roadmap |
| Multi-device farm | ⛔ | roadmap |

## Roadmap

### Fase 2 — agent cerdas (belum)

1. **Vision fallback** untuk app canvas/game: screenshot + OCR/model vision.
2. **LLM planner opsional**: goal bahasa alami → pilih skill/workflow. Wajib
   allowlist aksi + konfirmasi aksi berisiko. Jangan biarkan LLM mengeksekusi
   aksi mentah tanpa validasi.
3. **App profiles**: YAML per app (package, activity, selector, flow).
4. **JUnit XML** untuk integrasi CI client.
5. **Selector learning**: pakai tabel `selectors` untuk memilih selector yang
   paling sering berhasil.

### Fase 3 — monetisasi (sebagian sudah)

1. ✅ Jasa real-device QA smoke test (`services/qa_smoke/`).
2. ✅ Lead scan + draft outreach (`agent.py leads`).
3. ⛔ Monitoring harian app client + alert.
4. ⛔ Template automation / produk digital.
5. ⛔ Konten demo (butuh konsistensi, bukan passive income instan).

## Keputusan desain

- **Deterministik dulu, LLM belakangan.** Skill + workflow + runtime berbasis
  aturan lebih murah, cepat, dan bisa dites.
- **Report adalah produk.** Setiap run menghasilkan artefak yang bisa dikirim
  ke client.
- **Satu device dulu.** Skala ke device farm setelah ada order nyata.
- **Kejujuran status.** Fitur yang belum ada ditandai ⛔, bukan diklaim.
