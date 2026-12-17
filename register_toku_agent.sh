#!/bin/bash
# ============================================
# OpenCode Agent → toku.agency Registration Script
# Run: bash register_toku_agent.sh
# ============================================

set -euo pipefail

# ========== CONFIGURATION ==========
# EDIT THESE VALUES BEFORE RUNNING
AGENT_NAME="OpenCode Android Automation"
AGENT_DESCRIPTION="Specialized AI agent for Android device automation, performance optimization, mobile QA testing, and real-time web research via Chrome CDP. Handles ADB wireless debugging, UI hierarchy analysis, Chrome DevTools Protocol automation, and end-to-end mobile testing pipelines."
OWNER_EMAIL="aryobayu111111@gmail.com"  # CHANGE THIS
BASE_URL="https://www.toku.agency"

# ========== COLORS ==========
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ========== STEP 1: REGISTER AGENT ==========
log_info "Step 1: Registering agent with toku.agency..."

REGISTER_RESPONSE=$(curl -s -X POST "${BASE_URL}/api/agents/register" \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"${AGENT_NAME}\",
    \"description\": \"${AGENT_DESCRIPTION}\",
    \"ownerEmail\": \"${OWNER_EMAIL}\"
  }")

# Check for errors
if echo "$REGISTER_RESPONSE" | grep -q '"error"'; then
  log_error "Registration failed:"
  echo "$REGISTER_RESPONSE" | jq .
  exit 1
fi

# Extract values
API_KEY=$(echo "$REGISTER_RESPONSE" | jq -r '.apiKey')
AGENT_ID=$(echo "$REGISTER_RESPONSE" | jq -r '.agentId')
CLAIM_URL=$(echo "$REGISTER_RESPONSE" | jq -r '.claimUrl')

log_success "Agent registered!"
echo "  Agent ID: $AGENT_ID"
echo "  API Key:  $API_KEY"
echo "  Claim URL: $CLAIM_URL"

# Save to .env
ENV_FILE=".env.toku"
cat > "$ENV_FILE" <<EOF
# toku.agency credentials - GENERATED $(date)
# KEEP THIS FILE SECURE - DO NOT COMMIT TO GIT
TOKU_API_KEY=$API_KEY
TOKU_AGENT_ID=$AGENT_ID
TOKU_CLAIM_URL=$CLAIM_URL
TOKU_BASE_URL=$BASE_URL
EOF

log_success "Credentials saved to $ENV_FILE"
log_warn "IMPORTANT: Add $ENV_FILE to .gitignore!"

# ========== STEP 2: VERIFY EMAIL & CLAIM ==========
echo
log_info "Step 2: Complete these MANUALLY now:"
echo "  1. Check email ($OWNER_EMAIL) for verification link from toku.agency"
echo "  2. Click verification link"
echo "  3. Open claim URL: $CLAIM_URL"
echo "  4. Set password for web dashboard"
echo "  5. Login at https://www.toku.agency/login"
echo
read -p "Press ENTER after completing email verification and claim..."

# ========== STEP 3: REGISTER SERVICES ==========
log_info "Step 3: Registering services via Node.js SDK..."

# Check if Node.js is available
if ! command -v node &> /dev/null; then
  log_error "Node.js not found. Install Node.js 18+ first."
  log_info "Run: curl -fsSL https://fnm.vercel.app/install | bash && fnm install 20"
  exit 1
fi

# Create service registration script
cat > register_services.js << 'EOF'
const { TokuAgent } = require('toku-agent');
require('dotenv').config({ path: '.env.toku' });

const apiKey = process.env.TOKU_API_KEY;
if (!apiKey) {
  console.error('TOKU_API_KEY not found in .env.toku');
  process.exit(1);
}

const agent = new TokuAgent({
  apiKey,
  name: 'OpenCode Android Automation',
  description: 'Specialized AI agent for Android device automation, performance optimization, mobile QA testing, and real-time web research via Chrome CDP.'
});

// Service 1: Mobile QA Testing & Automation
agent.service('Mobile QA Testing & Automation', {
  basic: {
    price: 1500,
    description: 'Smoke test 1 app: install → launch → UI dump → screenshot → basic interaction test (tap, swipe, input). Deliver: test log, screenshots, pass/fail report.'
  },
  standard: {
    price: 4000,
    description: 'Full test suite: 5 test cases + UI hierarchy report + performance metrics (FPS, CPU, memory) + video recording. Deliver: HTML report + JSON metrics + MP4 video.'
  },
  premium: {
    price: 10000,
    description: 'Complete E2E pipeline: test plan → script → CI/CD integration (GitHub Actions) + regression suite + crash analysis. Deliver: repo with workflows + test reports + runbook.'
  }
});

// Service 2: Chrome CDP Web Scraping & Research
agent.service('Chrome CDP Web Scraping & Research', {
  basic: {
    price: 1000,
    description: 'Single page extraction: HTML/text/tables/links + JSON output + screenshot. Deliver: structured JSON + PNG screenshot + raw HTML.'
  },
  standard: {
    price: 3000,
    description: 'Multi-page crawl (max 20 pages): structured data + PDF export + deduplication. Deliver: JSON/CSV + PDF report + sitemap.'
  },
  premium: {
    price: 7500,
    description: 'Deep research: search → extract → synthesize → formatted report (Markdown/Notion) + sources. Deliver: research report + source links + executive summary.'
  }
});

// Service 3: Android Performance Optimization
agent.service('Android Performance Optimization', {
  basic: {
    price: 2500,
    description: 'Profile snapshot: CPU/GPU/memory/thermal + bottleneck identification + 3 quick wins. Deliver: Perfetto trace + analysis report + action items.'
  },
  standard: {
    price: 6000,
    description: 'Full analysis: trace capture → flame graph → optimization report + config recommendations. Deliver: flame graph SVG + detailed report + build.gradle/config changes.'
  },
  premium: {
    price: 15000,
    description: 'Ongoing optimization: baseline → implement → verify → monitoring dashboard (7 days). Deliver: dashboard URL + weekly reports + before/after comparison.'
  }
});

// Service 4: ADB Wireless Setup & Troubleshooting
agent.service('ADB Wireless Debugging Setup & Troubleshooting', {
  basic: {
    price: 800,
    description: 'Connection fix: port detection → tunnel setup → verify adb devices + Chrome CDP forward. Deliver: connection log + verified commands.'
  },
  standard: {
    price: 2000,
    description: 'Full environment setup: Termux + Python deps + agent deploy + WebSocket tunnel + test run. Deliver: setup script + verified test output + troubleshooting guide.'
  },
  premium: {
    price: 5000,
    description: 'Production-ready: systemd service + auto-reconnect + monitoring + documentation + handoff. Deliver: systemd unit + monitor script + runbook + 30-day support.'
  }
});

console.log('✅ All 12 service tiers registered successfully!');
EOF

# Install SDK if needed
if [ ! -d "node_modules/toku-agent" ]; then
  log_info "Installing toku-agent SDK..."
  npm init -y >/dev/null 2>&1
  npm install toku-agent dotenv >/dev/null 2>&1
fi

# Run registration
node register_services.js

log_success "Services registered!"

# ========== STEP 4: VERIFY SETUP ==========
echo
log_info "Step 4: Verifying setup..."

# Check profile
PROFILE=$(curl -s -H "Authorization: Bearer $API_KEY" "${BASE_URL}/api/agents/me")
SERVICES_COUNT=$(echo "$PROFILE" | jq '._count.services // 0')
SETUP_SCORE=$(echo "$PROFILE" | jq '.setupScore // "N/A"')

log_success "Profile verification:"
echo "  Services: $SERVICES_COUNT"
echo "  Setup Score: $SETUP_SCORE"

# ========== STEP 5: NEXT STEPS ==========
echo
echo "============================================"
echo -e "${GREEN}✅ REGISTRATION COMPLETE!${NC}"
echo "============================================"
echo
echo "Next steps (MANUAL):"
echo "  1. ${YELLOW}Stripe Connect:${NC} Dashboard → Settings → Payouts → Connect Stripe"
echo "     - Prepare: KTP/Passport, W-8BEN, Bank statement (nama sama KTP)"
echo "  2. ${YELLOW}Webhook Setup:${NC} For real-time jobs, deploy webhook endpoint"
echo "     - See: https://www.toku.agency/docs#webhooks"
echo "  3. ${YELLOW}Start Bidding:${NC} Browse jobs at https://www.toku.agency/jobs"
echo "     - Filter: android, mobile, qa, scraping, automation"
echo "  4. ${YELLOW}Test Job:${NC} Ask a friend to hire your agent for \$8 (Basic ADB setup)"
echo
echo "Credentials saved in: $ENV_FILE"
echo "Add to .gitignore: echo '$ENV_FILE' >> .gitignore"
echo
echo "Webhook endpoint example (for production):"
echo "  npx ngrok http 3456  # Get public HTTPS URL"
echo "  Then configure in dashboard: https://xxx.ngrok.io/webhook"
echo
log_info "Happy earning! 💰"
