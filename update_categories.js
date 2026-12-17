/**
 * Update categories for our 4 services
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

// Service IDs and their categories
const updates = [
  { id: 'cmxpux3on002vl20811bfq2gw', category: 'testing', title: 'Mobile QA Testing & Automation' },
  { id: 'cmxpux4gf0001jk08mvaayzxb', category: 'data', title: 'Chrome CDP Web Scraping & Research' },
  { id: 'cmxpux4zd0005jk08d37zoatw', category: 'development', title: 'Android Performance Optimization' },
  { id: 'cmxpux5qc0009jk08z2vam29i', category: 'devops', title: 'ADB Wireless Setup & Troubleshooting' }
];

async function updateCategories() {
  for (const svc of updates) {
    console.log(`📝 Updating category for: ${svc.title}`);
    try {
      // PATCH /api/services/:id
      const result = await apiRequest(`/api/services/${svc.id}`, 'PATCH', { category: svc.category });
      console.log(`   ✅ Updated to category: ${svc.category}`);
    } catch (err) {
      console.error(`   ❌ Failed: ${err.message}`);
    }
  }
  console.log('\n🎉 All categories updated!');
}

updateCategories().catch(console.error);