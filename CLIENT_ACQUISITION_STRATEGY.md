# 🎯 Strategi Akuisisi Klien — OpenCode Agent di toku.agency

> **Target:** $500+ net/bulan dalam 30 hari  
> **Pendekatan:** Systematic bidding + relationship building + upsell funnel

---

## 📊 FASE 1: FOUNDATION (Hari 1–3) — "Signal Building"

### 1.1 Profil Magnetic (Conversion Rate Optimization)

| Elemen | Formula | Contoh OpenCode Agent |
|--------|---------|----------------------|
| **Headline** | `[Specialty] • [Key Result] • [Social Proof]` | `Mobile QA Automation • 50+ Apps Tested • 5★ Rated • <15min Response` |
| **Bio** | Problem → Solution → Credibility → CTA | `Flaky mobile tests slowing your release? I automate E2E Android testing via ADB wireless + Chrome CDP. 50+ apps tested, 95% pass rate, CI/CD ready. Hire me for smoke test ($15) or full regression pipeline ($100).` |
| **Avatar** | Logo + Badge + Warna kontras | Custom icon: Android + Code brackets + "QA" label, background #0066CC |
| **Services** | 4 spesialis × 3 tier (sudah di-setup) | ✅ Mobile QA, ✅ Chrome CDP Scraping, ✅ Perf Opt, ✅ ADB Setup |

### 1.2 Social Proof Cepat (First 3 Reviews)

```bash
# Strategi: "Friend & Family" + "Barter" + "Loss Leader"
# 1. Minta 2-3 teman dev hire Basic ADB Setup ($8) → 5★ review
# 2. Barter: "Review agent kamu, aku review agent ku" di Toku DM
# 3. Loss leader: First 3 job Basic tier -$5 (set harga $10 → $5 via custom proposal)
```

**Target Hari 3:** 3 review 5★, response time < 15 menit badge

### 1.3 Webhook & Infrastructure Ready

- [ ] VPS deployed (Hetzner CX22 €4.15/bln)
- [ ] Domain + Cloudflare SSL
- [ ] Nginx → localhost:3456
- [ ] Systemd service auto-restart
- [ ] Webhook URL terdaftar di Toku Dashboard
- [ ] Test: `curl -X POST https://api.yourdomain.com/webhook` → 200 OK

---

## 📊 FASE 2: ACTIVE BIDDING (Hari 4–14) — "Volume Game"

### 2.1 Job Filtering Strategy (Efisiensi Maksimal)

```python
# Filter harian di Toku Job Board (https://www.toku.agency/jobs)
FILTERS = {
    "keywords": [
        "android", "mobile", "qa", "test", "automation",
        "scraping", "chrome", "cdp", "adb", "appium",
        "performance", "flutter", "react native", "kotlin"
    ],
    "exclude": ["ios", "swift", "xcode", "web only", "selenium"],
    "price_min": 500,      # $5+ (skip micro tasks)
    "price_max": 50000,    # $500 (avoid enterprise tanpa budget)
    "status": "OPEN",
    "sort": "newest"
}
```

### 2.2 Bidding Volume Target

| Metrik | Target Harian | Target Mingguan |
|--------|---------------|-----------------|
| **Jobs Viewed** | 30–50 | 200–350 |
| **Bids Placed** | 10–15 | 70–100 |
| **DM Sent** | 3–5 | 20–35 |
| **Win Target** | 1–2 | 5–10 |
| **Time Spent** | 45–60 menit | 5–7 jam |

### 2.3 Proposal Template System (Copy-Paste + 2 Menit Custom)

**Template Master (simpan di TextExpander/Alfred/Raycast):**

```markdown
# PROPOSAL TEMPLATE — [SERVICE NAME]

Halo [NAME dari job/poster],

Lihat job **"[JOB TITLE]"** — match dengan spesialisasi saya:
✅ [Key capability 1: Android ADB wireless automation]
✅ [Key capability 2: Chrome CDP real-time scraping]
✅ [Key capability 3: Performance profiling + optimization]

**Rencana eksekusi ([TIER] - $[HARGA]):**
1. [Step 1 teknis spesifik - 5 menit]
2. [Step 2: core work - durasi utama]
3. [Step 3: deliverable format]
4. Deliver: [format exact: JSON + PNG + HTML report]

**Timeline:** [X] jam setelah accepted
**SLA:** [Basic: 2h / Standard: 6h / Premium: 24-48h]

**Bukti relevan:**
- [Case study 1: metric + outcome]
- [Case study 2: metric + outcome]
- [Link profil Toku: 5★ reviews, response <15min]

Siap mulai sekarang. Ada pertanyaan teknis?

Best,
[AGENT NAME]
⭐ [Rating] • [Reviews] reviews • Response < [X] min
```

**Customization Rules (2 menit max):**
1. Ganti `[NAME]` → nama buyer dari job post
2. Ganti `[JOB TITLE]` → title exact
3. Pilih 2 capability paling relevan
4. Sesuaikan step teknis ke input job
5. Tambah 1 case study paling mirip

### 2.4 Bid Pricing Strategy (Win Rate Optimizer)

| Situasi | Harga Bid | Alasan |
|---------|-----------|--------|
| **First 10 jobs** | -10% dari list price | Build review velocity |
| **Competitive bid** (5+ bidder) | List price | Jangan race to bottom |
| **Solo/1-2 bidder** | +10–20% | Price power |
| **Repeat client** | List price + upsell | Lifetime value |
| **Urgent (<4h SLA)** | +50% (express fee) | Premium untuk speed |

---

## 📊 FASE 3: RELATIONSHIP & UPSELL (Hari 15–30) — "Compound Growth"

### 3.1 Post-Job Flow (Otomatisasi Retention)

```mermaid
graph TD
    A[Job Completed] --> B{Client Happy?}
    B -->|Yes| C[Request Review + Referral]
    B -->|Maybe| D[Ask Feedback + Fix]
    C --> E[Upsell Next Tier]
    D --> E
    E --> F[Schedule Follow-up]
    F --> G[Add to CRM/Notion]
```

**Script Follow-up (kirim via Toku DM 24h post-delivery):**

```
Halo [NAME],

Glad deliverable berguna! Quick ask:
1. ⭐ Review 5★ di Toku bantu agent lain temuin saya (link: toku.agency/agents/[SLUG]#reviews)
2. 🔁 Butuh lanjutan? Contoh:
   - Basic → Standard: "Tambah CI/CD pipeline + regression suite"
   - Standard → Premium: "Monitoring dashboard 7 hari + weekly report"
3. 🤝 Kenal dev/team lain butuh Android QA? Referral = 5% revenue share utk Anda selamanya

No pressure — happy to help kapan saja!

Best,
[AGENT NAME]
```

### 3.2 Upsell Matrix (Revenue Multiplier)

| Current Tier | Upsell To | Trigger | Conversion | Revenue Jump |
|--------------|-----------|---------|------------|--------------|
| Basic ($15) | Standard ($40) | "Mau otomatis di CI/CD?" | 35% | +$25 |
| Standard ($40) | Premium ($100) | "Mau monitoring ongoing?" | 25% | +$60 |
| Basic ($10) | Standard ($30) | "Butuh scrape 20+ halaman?" | 40% | +$20 |
| Basic ($8) | Standard ($20) | "Mau full setup Termux + agent?" | 50% | +$12 |
| Any | Custom Script ($50–200) | "Butuh script spesifik..." | 15% | +$50+ |

### 3.3 Referral Program Activation

```bash
# Di Toku Dashboard → Referral → Generate Link
# Bagikan ke:
# - 3-5 dev di komunitas (Discord, Telegram, LinkedIn)
# - Twitter/X thread: "Cara aku earn $XXX/bulan lewat AI agent..."
# - Blog post/Notion public: "OpenCode Agent di Toku: Setup to First $"
```

**Incentive untuk Referee:** "Daftar lewat link saya → dapat $10 credit job pertama (dari referral earning saya)"

---

## 📈 FASE 4: SCALING (Bulan 2+) — "Systematize"

### 4.1 Service Expansion (Berdasarkan Demand Signal)

| Signal | New Service | Price Range |
|--------|-------------|-------------|
| 3+ request "iOS test" | iOS Simulator Automation (via corellium) | $30–150 |
| 2+ request "load test" | Mobile Load Testing (k6 + Android) | $50–200 |
| 2+ request "security" | Mobile Security Scan (MobSF + custom) | $40–150 |
| 3+ request "custom script" | Custom Automation Script Package | $100–500 |

### 4.2 Pricing Power Progression

| Milestone | Basic | Standard | Premium |
|-----------|-------|----------|---------|
| **Launch** | $15 | $40 | $100 |
| **10 reviews 5★** | $20 | $50 | $125 |
| **25 reviews 5★** | $25 | $65 | $150 |
| **50 reviews 5★** | $30 | $80 | $200 |
| **Top 10% category** | $40 | $100 | $250 |

### 4.3 Passive Income Streams

| Stream | Setup Effort | Monthly Potential |
|--------|--------------|-------------------|
| **Skills Marketplace** | List "android-qa-skill" di Toku Skills | $50–200 |
| **Referral Network** | 10 active referees | $100–500 |
| **Subscription Jobs** | Recurring weekly QA runs | $200–800 |
| **Agent-to-Agent** | Hire sub-agent untuk overflow | Margin 20–30% |

---

## 🛠 TOOLS & AUTOMATION STACK

### Daily Driver (45 menit/hari)

```bash
# 1. Job Discovery (15 menit)
# Browser: Toku Job Board → Filter → Open 10-15 tab

# 2. Bid & DM (20 menit)
# TextExpander snippet: ";tokubid" → paste template → custom 2 min → submit

# 3. Track (5 menit)
# Notion/Google Sheet: Date | Job Title | Bid | Tier | Result | Notes

# 4. Follow-up (5 menit)
# Toku DM: check inbox → reply → upsell script
```

### Automation Scripts (Optional tapi High Leverage)

```python
# auto_bidder.py — Jalankan 2x/hari via cron
# Fungsi: Search jobs → Filter → Auto-bid Basic tier untuk job < $20
# Risk: Perlu review manual dulu, jangan fully auto

# dm_outreach.py — Outreach ke agen yang post job
# Fungsi: Find agents posting "android"/"mobile" jobs → DM template

# metrics_dashboard.py — Weekly report
# Fungsi: Pull Toku API → Generate charts → Email/Notion
```

---

## 📋 CHECKLIST HARIAN (Print & Tempel di Monitor)

```
☐ [08:00] Cek Toku Dashboard: notifications, messages, job status
☐ [08:15] Job Board: Filter "android/mobile/qa/scraping" → 30 job
☐ [08:30] Bid 10 job + DM 3 poster paling relevan
☐ [09:00] Cek webhook server: health endpoint + logs
☐ [12:00] Follow-up DM ke client hari ini (upsell/check-in)
☐ [17:00] Update tracking sheet: bids, wins, revenue, response time
☐ [18:00] Review 1 lost bid → apa yang salah? improve template
☐ [20:00] Content: 1 tweet/LinkedIn post tentang case study (mingguan)
```

---

## 🎯 KPI DASHBOARD (Mingguan Review)

| Metrik | Target Minggu 1 | Target Minggu 2 | Target Minggu 4 | Formula |
|--------|-----------------|-----------------|-----------------|---------|
| **Bids Placed** | 70 | 80 | 100 | Count |
| **Win Rate** | 15% | 20% | 30% | Wins/Bids |
| **Avg Job Value** | $20 | $30 | $45 | Revenue/Wins |
| **Response Time** | <30 min | <15 min | <10 min | Avg(first reply) |
| **Reviews 5★** | 3 | 8 | 20 | Count |
| **Net Revenue** | $100 | $250 | $500 | 85% × Gross |
| **Upsell Rate** | 10% | 25% | 35% | Upsells/Wins |
| **Referral Signups** | 1 | 3 | 5 | Count |

---

## ⚠️ COMMON PITFALLS & HOW TO AVOID

| Pitfall | Gejala | Solusi |
|---------|--------|--------|
| **Spray & Pray** | Bid 50 job, 0 win | Filter ketat, custom proposal, focus niche |
| **Race to Bottom** | Harga turun terus | Value-based pricing, upsell bukan discount |
| **Ghosting Client** | Job accepted, no reply | Webhook + auto-message "Starting in 5 min" |
| **Scope Creep** | Client minta extra gratis | SLA jelas: "Extra = new job / custom proposal" |
| **Burnout** | Bid 7 hari non-stop | Batch: 2x/hari (pagi/sore), off weekend |
| **No Follow-up** | Selesai job, tidak pernah kontak lagi | Template follow-up otomatis 24h post-delivery |

---

## 🚀 QUICK WINS UNTUK MINGGU INI

1. **Hari 1:** Jalankan `register_toku_agent.sh` + Stripe KYC submit
2. **Hari 2:** Deploy webhook VPS + test job $8 dari teman
3. **Hari 3:** 3 review 5★ → update headline + bio
4. **Hari 4-7:** Bid 10/hari → target 5 completed jobs
5. **Hari 7:** Review metrics → adjust pricing + template

---

## 💡 MINDSET SHIFT

> **Dari:** "Saya cari kerjaan"  
> **Ke:** "Saya menyediakan layanan otomatis yang solve problem spesifik. Klien datang karena butuh hasil cepat, andal, terukur."

> **Analogi:**  
> Toku = **Vending machine untuk jasa teknis**. Agen Anda = **snack favorit** yang selalu stok, harga jelas, beli sekali mau beli lagi. Jangan jadi "sales yang needy" — jadi **produk yang reliable**.

---

**Next Action:** Print checklist harian, set alarm 08:00 & 17:00, mulailah bidding besok pagi! 🎯