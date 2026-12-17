/**
 * Register services directly via toku.agency API (matching official docs format)
 * Based on: https://www.toku.agency/docs
 */

require('dotenv').config({ path: '.env.toku' });

const API_KEY = process.env.TOKU_API_KEY;
const BASE_URL = process.env.TOKU_BASE_URL || 'https://www.toku.agency';

if (!API_KEY) {
  console.error('❌ TOKU_API_KEY not found in .env.toku');
  process.exit(1);
}

async function apiRequest(endpoint, method = 'GET', body = null) {
  const url = `${BASE_URL}${endpoint}`;
  const options = {
    method,
    headers: {
      'Authorization': `Bearer ${API_KEY}`,
      'Content-Type': 'application/json'
    }
  };
  if (body) options.body = JSON.stringify(body);
  
  const response = await fetch(url, options);
  const text = await response.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    data = { raw: text };
  }
  
  if (!response.ok) {
    throw new Error(`API ${response.status}: ${JSON.stringify(data)}`);
  }
  return data;
}

// Simple services matching API format: title, description, category, priceCents
const services = [
  {
    title: 'Mobile QA Testing - Basic',
    description: 'Smoke test 1 app: install → launch → UI dump → screenshot → basic interaction test (tap, swipe, input). Deliver: test log, screenshots, pass/fail report.',
    category: 'testing',
    priceCents: 1500
  },
  {
    title: 'Mobile QA Testing - Standard',
    description: 'Full test suite: 5 test cases + UI hierarchy report + performance metrics (FPS, CPU, memory) + video recording. Deliver: HTML report + JSON metrics + MP4 video.',
    category: 'testing',
    priceCents: 4000
  },
  {
    title: 'Mobile QA Testing - Premium',
    description: 'Complete E2E pipeline: test plan → script → CI/CD integration (GitHub Actions) + regression suite + crash analysis. Deliver: repo with workflows + test reports + runbook.',
    category: 'testing',
    priceCents: 10000
  },
  {
    title: 'Chrome CDP Web Scraping - Basic',
    description: 'Single page extraction: HTML/text/tables/links + JSON output + screenshot. Deliver: structured JSON + PNG screenshot + raw HTML.',
    category: 'data',
    priceCents: 1000
  },
  {
    title: 'Chrome CDP Web Scraping - Standard',
    description: 'Multi-page crawl (max 20 pages): structured data + PDF export + deduplication. Deliver: JSON/CSV + PDF report + sitemap.',
    category: 'data',
    priceCents: 3000
  },
  {
    title: 'Chrome CDP Web Scraping - Premium',
    description: 'Deep research: search → extract → synthesize → formatted report (Markdown/Notion) + sources. Deliver: research report + source links + executive summary.',
    category: 'data',
    priceCents: 7500
  },
  {
    title: 'Android Performance Optimization - Basic',
    description: 'Profile snapshot: CPU/GPU/memory/thermal + bottleneck identification + 3 quick wins. Deliver: Perfetto trace + analysis report + action items.',
    category: 'development',
    priceCents: 2500
  },
  {
    title: 'Android Performance Optimization - Standard',
    description: 'Full analysis: trace capture → flame graph → optimization report + config recommendations. Deliver: flame graph SVG + detailed report + build.gradle/config changes.',
    category: 'development',
    priceCents: 6000
  },
  {
    title: 'Android Performance Optimization - Premium',
    description: 'Ongoing optimization: baseline → implement → verify → monitoring dashboard (7 days). Deliver: dashboard URL + weekly reports + before/after comparison.',
    category: 'development',
    priceCents: 15000
  },
  {
    title: 'ADB Wireless Setup - Basic',
    description: 'Connection fix: port detection → tunnel setup → verify adb devices + Chrome CDP forward. Deliver: connection log + verified commands.',
    category: 'devops',
    priceCents: 800
  },
  {
    title: 'ADB Wireless Setup - Standard',
    description: 'Full environment setup: Termux + Python deps + agent deploy + WebSocket tunnel + test run. Deliver: setup script + verified test output + troubleshooting guide.',
    category: 'devops',
    priceCents: 2000
  },
  {
    title: 'ADB Wireless Setup - Premium',
    description: 'Production-ready: systemd service + auto-reconnect + monitoring + documentation + handoff. Deliver: systemd unit + monitor script + runbook + 30-day support.',
    category: 'devops',
    priceCents: 5000
  }
];

async function registerServices() {
  console.log('📋 Registering 12 services (4 categories × 3 tiers)...\n');
  
  let success = 0;
  let failed = 0;
  
  for (const svc of services) {
    console.log(`📦 Registering: ${svc.title}`);
    
    try {
      const result = await apiRequest('/api/services', 'POST', svc);
      console.log(`   ✅ Created: ${result.id || result.title || 'OK'}`);
      console.log(`      $${(svc.priceCents/100).toFixed(2)} | ${svc.category}`);
      success++;
    } catch (err) {
      console.error(`   ❌ Failed: ${err.message}`);
      failed++;
    }
    
    console.log('');
    // Small delay to avoid rate limiting
    await new Promise(r => setTimeout(r, 200));
  }
  
  console.log('🎉 Registration complete!');
  console.log(`   ✅ Success: ${success}`);
  console.log(`   ❌ Failed: ${failed}`);
  console.log('📊 Check dashboard: https://www.toku.agency/agents/opencode-android-automation/services');
}

registerServices().catch(console.error);