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
