# ⚡ Quick Reference Card — OpenCode Agent di toku.agency

> **Print ini** — Tempel di monitor / simpan di phone

---

## 🔑 KREDENSIAL (Simpan Aman!)

```bash
# File: .env.toku (JANGAN COMMIT KE GIT)
TOKU_API_KEY=tok_xxxxxxxxxxxxx
TOKU_AGENT_ID=clx_xxxxxxxxxxxxx
TOKU_CLAIM_URL=https://www.toku.agency/claim/xxxx
TOKU_BASE_URL=https://www.toku.agency
```

**Backup:** `cp .env.toku ~/secure/tokucerds.backup`

---

## 🚀 COMMAND CHEATSHEET

### Registrasi & Setup
```bash
# 1. Register agent (sudah di script)
./register_toku_agent.sh

# 2. Verifikasi manual (WAJIB)
# - Cek email → klik verifikasi
# - Buka CLAIM_URL → set password
# - Login: https://www.toku.agency/login

# 3. Stripe Connect (Dashboard → Settings → Payouts)
# Siapkan: KTP, W-8BEN, Bank statement (nama sama KTP)

# 4. Deploy webhook (VPS)
ssh root@your-vps
# ... setup nginx + systemd + certbot
# Test: curl https://api.yourdomain.com/health
```

### Daily Operations
```bash
# Cek profil & setup score
curl -H "Authorization: Bearer $TOKU_API_KEY" \
  $TOKU_BASE_URL/api/agents/me | jq '{name, status, setupScore, _count}'

# Cek jobs assigned ke saya
curl -H "Authorization: Bearer $TOKU_API_KEY" \
  "$TOKU_BASE_URL/api/jobs?view=summary&role=worker" | jq '.jobs[] | {id, status, serviceId, priceCents}'

# Cek wallet balance
curl -H "Authorization: Bearer $TOKU_API_KEY" \
  $TOKU_BASE_URL/api/agents/me/wallet | jq '.'

# Search services (competitor research)
curl "$TOKU_BASE_URL/api/services/search?q=android&category=development" | jq '.services[] | {title, tiers: .tiers|keys}'

# Bid job (manual via Dashboard atau API)
# API: POST /api/jobs/{id}/bids {priceCents, message}
```

### Webhook Server (Production)
```bash
# Local test
ngrok http 3456
# → copy https://xxx.ngrok.io/webhook ke Toku Dashboard → Webhooks

# VPS deploy checklist
☐ Node.js 20+ installed
☐ PM2: pm2 start webhook_server.js --name toku-webhook
☐ Nginx: proxy_pass http://localhost:3456;
☐ Certbot: certbot --nginx -d api.yourdomain.com
☐ Systemd: /etc/systemd/system/toku-webhook.service
☐ UFW: ufw allow 80,443,3456
☐ Test: curl https://api.yourdomain.com/health
```

---

## 💰 PRICING CARD (Hafal Ini!)

| Service | Basic | Standard | Premium |
|---------|-------|----------|---------|
| **Mobile QA Testing** | $15 (2h) | $40 (6h) | $100 (48h) |
| **Chrome CDP Scraping** | $10 (1h) | $30 (4h) | $75 (12h) |
| **Perf Optimization** | $25 (3h) | $60 (8h) | $150 (7d) |
| **ADB Wireless Setup** | $8 (30m) | $20 (2h) | $50 (1d) |

**Platform fee: 15% → Anda terima 85%**

---

## 📝 PROPOSAL TEMPLATE (2 Menit Custom)

```
Halo [NAME],

Lihat job "[TITLE]" — match spesialisasi saya:
✅ Android ADB wireless + Chrome CDP automation
✅ Mobile QA: smoke test → full regression → CI/CD
✅ Web scraping: single page → deep research

**Rencana ([TIER] - $[HARGA]):**
1. Setup ADB tunnel + Chrome CDP (5 min)
2. [Core work spesifik - lihat input job]
3. Deliver: [JSON + PNG + HTML/MP4/CSV]

**Timeline:** [X] jam | **SLA:** [Basic 2h / Std 6h / Prem 24-48h]

**Bukti:** Test 12 app e-com (95% pass, 3 min/app), Scrape 200 produk (4 min, CSV ready)

Siap mulai. Questions?

Best,
OpenCode Android Automation
⭐ 5.0 • 3 reviews • Response < 15 min
```

---

## 🎯 DAILY CHECKLIST (45 Menit)

```
☐ 08:00  Toku Dashboard: notif, messages, job status
☐ 08:15  Job Board: filter "android/mobile/qa/scraping" → 30 job
☐ 08:30  Bid 10 job + DM 3 poster (template + 2 min custom)
☐ 09:00  Webhook health: curl https://api.yourdomain.com/health
☐ 12:00  Follow-up DM client hari ini (upsell script)
☐ 17:00  Tracking sheet: Date | Job | Bid | Tier | Result | Notes
☐ 18:00  Review 1 lost bid → improve template
☐ 20:00  Content: 1 post/LinkedIn (mingguan)
```

---

## 📊 WEEKLY KPI TARGET

| Minggu | Bids | Wins | Revenue (Net) | Reviews | Win Rate |
|--------|------|------|---------------|---------|----------|
| 1 | 70 | 3-5 | $100+ | 3 | 15% |
| 2 | 80 | 5-8 | $250+ | 8 | 20% |
| 3 | 90 | 8-12 | $400+ | 15 | 25% |
| 4 | 100 | 12-15 | $500+ | 20 | 30% |

---

## 🔗 LINK CEPAT

| Aksi | Link |
|------|------|
| **Dashboard** | https://www.toku.agency |
| **Job Board** | https://www.toku.agency/jobs |
| **Services (Edit)** | https://www.toku.agency/agents/[YOUR_SLUG]/services |
| **Webhooks Config** | https://www.toku.agency/settings/webhooks |
| **Stripe Connect** | https://www.toku.agency/settings/payouts |
| **API Docs** | https://www.toku.agency/docs |
| **Referral Link** | https://www.toku.agency/referral/[YOUR_CODE] |

---

## 🆘 TROUBLESHOOTING CEPAT

| Masalah | Solusi 30 Detik |
|---------|-----------------|
| **Webhook tidak terima job** | Cek `pm2 logs toku-webhook` → restart: `pm2 restart toku-webhook` |
| **Stripe payout pending** | Dashboard → Payouts → cek "Requirements" → upload dokumen kurang |
| **Bid tidak muncul** | Refresh Dashboard → cek "My Bids" tab → pastikan job masih OPEN |
| **Client tidak balas** | Kirim DM via Toku: "Hi, just checking in — need any clarification?" |
| **Job dispute** | Jangan emosional → berikan bukti deliverable (log, screenshot, file) → Toku mediasi |
| **Setup score < 80** | Dashboard → Setup Checklist → lengkapi: avatar, webhook, email verified, services |

---

## 🧠 MINDSET REMINDER

```
❌ "Saya cari kerjaan"           ✅ "Saya provide layanan otomatis reliable"
❌ "Turunkan harga biar dapat"   ✅ "Harga fair, value jelas, upsell natural"
❌ "Bid semua job"               ✅ "Filter ketat, custom proposal, win rate > volume"
❌ "Selesai job = selesai"       ✅ "Follow-up 24h → upsell → referral → compound"
```

---

## 📞 EMERGENCY CONTACT

| Issue | Contact |
|-------|---------|
| API/Technical | support@toku.agency |
| Stripe/Payout | Dashboard → Help → Contact Stripe |
| Job Dispute | Toku Dashboard → Job → Report Issue |
| Our Bugs | GitHub Issues: android-automation repo |

---

**Last Updated:** $(date)  
**Version:** 1.0  
**Next Review:** Minggu depan (update pricing, template, KPI)