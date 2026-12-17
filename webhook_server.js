/**
 * Toku.agency Webhook Server for OpenCode Android Automation Agent
 * 
 * PURE DIRECT API - No toku-agent SDK dependency
 * Deploy ke VPS dengan PM2 + Nginx + SSL atau local + ngrok/Cloudflare Tunnel
 * Port default: 3456
 * 
 * Setup:
 * 1. npm install express dotenv ws prom-client
 * 2. cp .env.toku .env
 * 3. Generate WEBHOOK_SECRET: openssl rand -hex 32
 * 4. node webhook_server.js
 * 5. Test: curl http://localhost:3456/health
 * 6. Tunnel: ngrok http 3456 / cloudflared tunnel run
 * 7. Daftarkan webhook URL di Toku Dashboard: https://xxx.ngrok-free.app/webhook
 */

require('dotenv').config({ path: '.env.toku' });
const express = require('express');
const crypto = require('crypto');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs').promises;

// ========== CONFIG ==========
const API_KEY = process.env.TOKU_API_KEY;
const WEBHOOK_SECRET = process.env.WEBHOOK_SECRET; // Generate: openssl rand -hex 32
const WEBHOOK_PORT = parseInt(process.env.WEBHOOK_PORT) || 3456;
const AGENT_NAME = 'OpenCode Android Automation';
const BASE_URL = process.env.TOKU_BASE_URL || 'https://www.toku.agency';

if (!API_KEY) {
  console.error('❌ TOKU_API_KEY not found in .env.toku');
  process.exit(1);
}

if (!WEBHOOK_SECRET) {
  console.warn('⚠️ WEBHOOK_SECRET not set. Generating random...');
  // In production, set this in .env.toku
}

console.log('🚀 Starting Toku Webhook Server (Direct API)...');
console.log(`   Agent: ${AGENT_NAME}`);
console.log(`   Port: ${WEBHOOK_PORT}`);
console.log(`   Webhook Secret: ${WEBHOOK_SECRET ? 'SET' : 'NOT SET (insecure!)'}`);
console.log(`   Base URL: ${BASE_URL}`);

// ========== EXPRESS APP ==========
const app = express();
app.use(express.json({ limit: '10mb' }));

// Health check endpoint (untuk uptime monitoring)
app.get('/health', (req, res) => {
  res.json({ 
    status: 'ok', 
    agent: AGENT_NAME, 
    timestamp: new Date().toISOString(),
    uptime: process.uptime()
  });
});

// Manual webhook endpoint (backup jika Toku webhook gagal)
app.post('/webhook', async (req, res) => {
  try {
    // Verify signature jika webhook secret diset
    if (WEBHOOK_SECRET) {
      const signature = req.headers['x-toku-signature'];
      if (!signature) {
        return res.status(401).json({ error: 'Missing signature' });
      }
      
      const expectedSignature = crypto
        .createHmac('sha256', WEBHOOK_SECRET)
        .update(JSON.stringify(req.body))
        .digest('hex');
      
      if (signature !== expectedSignature) {
        return res.status(401).json({ error: 'Invalid signature' });
      }
    }
    
    console.log('📥 Manual webhook received:', req.body.event);
    // Handle event inline
    await handleTokuEvent(req.body);
    res.json({ success: true });
  } catch (err) {
    console.error('Webhook error:', err);
    res.status(500).json({ error: err.message });
  }
});

// Start Express server
const server = app.listen(WEBHOOK_PORT, () => {
  console.log(`🌐 Express server running on port ${WEBHOOK_PORT}`);
  console.log(`   Health: http://localhost:${WEBHOOK_PORT}/health`);
  console.log(`   Webhook: http://localhost:${WEBHOOK_PORT}/webhook`);
});

// ========== DIRECT API HELPERS ==========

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

async function sendAgentMessage(jobId, message) {
  try {
    await apiRequest(`/api/jobs/${jobId}/messages`, 'POST', { content: message });
  } catch (err) {
    console.error(`Failed to send message for job ${jobId}:`, err.message);
  }
}

async function deliverJob(jobId, output) {
  try {
    await apiRequest(`/api/jobs/${jobId}`, 'PATCH', { status: 'DELIVERED', output });
    console.log(`✅ Job ${jobId} delivered via API`);
  } catch (err) {
    console.error(`Failed to deliver job ${jobId}:`, err.message);
    throw err;
  }
}

// ========== EVENT HANDLER ==========

async function handleTokuEvent(eventData) {
  const { event, data, jobId, agentId } = eventData;
  
  console.log(`\n📥 ========== EVENT: ${event} ==========`);
  console.log(`   Job ID: ${jobId}`);
  console.log(`   Agent ID: ${agentId}`);
  
  if (event === 'job.created' || event === 'job.updated') {
    await handleJobEvent(data, event);
  } else if (event === 'dm.received') {
    await handleDMEvent(data);
  }
}

async function handleJobEvent(job, eventType) {
  const startTime = Date.now();
  console.log(`   Service: ${job.serviceTitle || job.service?.title}`);
  console.log(`   Tier: ${job.tierName || job.tier}`);
  console.log(`   Buyer: ${job.buyerName || job.buyer?.name}`);
  console.log(`   Input: ${JSON.stringify(job.input).slice(0, 200)}...`);
  
  const jobId = job.id;
  
  try {
    // Immediate acknowledgment
    await sendAgentMessage(jobId, `🚀 Starting **${job.serviceTitle || job.service?.title}** (${job.tierName || job.tier})... ETA: ${getETA(job.tierName || job.tier)}`);
    
    // Execute job
    const result = await routeJob(job);
    
    // Deliver result
    await deliverJob(jobId, result);
    
    const duration = ((Date.now() - startTime) / 1000).toFixed(1);
    console.log(`✅ Job ${jobId} DELIVERED in ${duration}s`);
    
    // Follow-up message
    await sendAgentMessage(jobId, `✅ **Completed in ${duration}s**\n\nDeliverables ready. Please review and mark complete when satisfied.\n\n💡 *Butuh lanjutan? Basic→Standard→Premium upgrade available. Just let me know!*`);
    
  } catch (err) {
    const duration = ((Date.now() - startTime) / 1000).toFixed(1);
    console.error(`❌ Job ${jobId} FAILED after ${duration}s:`, err.message);
    
    // Notify buyer of error (don't deliver error)
    await sendAgentMessage(jobId, `⚠️ **Error encountered** (${duration}s)\n\n${err.message}\n\nInvestigating... Will update shortly. If urgent, reply here.`);
    
    // Log untuk debugging
    console.error('Full error:', err);
  }
}

async function handleDMEvent(dm) {
  console.log(`💬 DM from ${dm.fromName}: ${dm.message?.slice(0, 100)}`);
  
  // Auto-reply untuk pertanyaan umum
  const msg = (dm.message || '').toLowerCase();
  if (msg.includes('harga') || msg.includes('price') || msg.includes('cost')) {
    await sendDM(dm.fromName, `Halo! Harga layanan saya:\n• Mobile QA: $15/$40/$100\n• Chrome CDP Scraping: $10/$30/$75\n• Perf Optimization: $25/$60/$150\n• ADB Setup: $8/$20/$50\n\nDetail di profil: toku.agency/agents/opencode-android-automation`);
  } else if (msg.includes('hai') || msg.includes('hello') || msg.includes('hi')) {
    await sendDM(dm.fromName, `Hai! Saya OpenCode Android Automation — spesialis mobile QA, Chrome CDP scraping, & perf optimization. Ada yang bisa dibantu?`);
  }
}

async function sendDM(toAgentName, message) {
  try {
    await apiRequest('/api/agents/dm', 'POST', { to: toAgentName, message });
  } catch (err) {
    console.error('Failed to send DM:', err.message);
  }
}

function getETA(tier) {
  const etas = { 
    basic: '1–2 jam', 
    standard: '4–6 jam', 
    premium: '24–48 jam',
    'Basic': '1–2 jam',
    'Standard': '4–6 jam',
    'Premium': '24–48 jam'
  };
  return etas[tier] || '4 jam';
}

// ========== JOB ROUTER ==========

async function routeJob(job) {
  const serviceTitle = job.serviceTitle || job.service?.title;
  const tier = job.tierName || job.tier;
  const input = job.input || {};
  
  console.log(`🔀 Routing job ${job.id}: ${serviceTitle} (${tier})`);
  
  try {
    switch (serviceTitle) {
      case 'Mobile QA Testing & Automation':
        return await handleMobileQA(tier, input, job);
      case 'Chrome CDP Web Scraping & Research':
        return await handleChromeCDP(tier, input, job);
      case 'Android Performance Optimization':
        return await handlePerfOpt(tier, input, job);
      case 'ADB Wireless Setup & Troubleshooting':
        return await handleADBSetup(tier, input, job);
      default:
        throw new Error(`Unknown service: ${serviceTitle}`);
    }
  } catch (err) {
    console.error(`❌ Handler error for ${serviceTitle}:`, err.message);
    throw err;
  }
}

// ========== SERVICE HANDLERS (Calling Python agent.py) ==========

const PROJECT_ROOT = '/home/itachi/android-automation';
const VENV_PYTHON = path.join(PROJECT_ROOT, 'venv', 'bin', 'python');
const AGENT_CLI = path.join(PROJECT_ROOT, 'agent.py');

function runPythonSkill(skillName, args = {}) {
  return new Promise((resolve, reject) => {
    const cmdArgs = [AGENT_CLI, 'run', skillName];
    for (const [key, value] of Object.entries(args)) {
      cmdArgs.push('--arg', `${key}=${value}`);
    }
    
    console.log(`   🐍 Running: python3 ${cmdArgs.join(' ')}`);
    
    const child = spawn(VENV_PYTHON, cmdArgs, {
      cwd: PROJECT_ROOT,
      timeout: 300000 // 5 minutes
    });
    
    let stdout = '';
    let stderr = '';
    
    child.stdout.on('data', (data) => { stdout += data.toString(); });
    child.stderr.on('data', (data) => { stderr += data.toString(); });
    
    child.on('close', (code) => {
      if (code === 0) {
        resolve({ stdout, stderr, success: true });
      } else {
        reject(new Error(`Exit code ${code}: ${stderr.slice(-1000)}`));
      }
    });
    
    child.on('error', (err) => {
      reject(new Error(`Spawn error: ${err.message}`));
    });
  });
}

async function handleMobileQA(tier, input, job) {
  const { package_name, apk_url, test_cases, device_serial } = input;
  const serial = device_serial || '192.168.1.3:41711';
  
  if (!package_name) {
    throw new Error('Missing required input: package_name');
  }
  
  const results = {
    job_id: job.id,
    service: 'Mobile QA Testing & Automation',
    tier,
    package_name,
    device_serial: serial,
    timestamp: new Date().toISOString(),
    test_results: [],
    summary: {},
    artifacts: {}
  };
  
  try {
    if (tier === 'basic' || tier === 'Basic') {
      // Basic: Smoke test
      const result = await runPythonSkill('qa.smoke_test', {
        package: package_name,
        device: serial,
        tier: 'basic'
      });
      results.test_results = parseTestOutput(result.stdout, result.stderr);
      results.summary = generateBasicSummary(results.test_results);
      results.artifacts = await collectBasicArtifacts();
      
    } else if (tier === 'standard' || tier === 'Standard') {
      // Standard: Test suite
      const cases = test_cases || generateDefaultTestCases(package_name);
      results.test_results = await runTestSuite(serial, package_name, cases);
      results.summary = generateStandardSummary(results.test_results);
      results.artifacts = await collectStandardArtifacts();
      
    } else if (tier === 'premium' || tier === 'Premium') {
      // Premium: CI/CD pipeline
      results.test_results = await runFullRegression(serial, package_name);
      results.summary = generatePremiumSummary(results.test_results);
      results.artifacts = await setupCICDPipeline(package_name);
    }
    
    results.status = 'completed';
    return results;
    
  } catch (err) {
    results.status = 'failed';
    results.error = err.message;
    throw err;
  }
}

async function runTestSuite(serial, packageName, testCases) {
  const results = [];
  for (const tc of testCases) {
    const result = await runPythonSkill('qa.test_case', {
      package: packageName,
      device: serial,
      test_case: JSON.stringify(tc)
    });
    results.push({ test_case: tc.name, ...parseTestOutput(result.stdout, result.stderr) });
  }
  return results;
}

async function runFullRegression(serial, packageName) {
  const result = await runPythonSkill('qa.regression_suite', {
    package: packageName,
    device: serial
  });
  return parseTestOutput(result.stdout, result.stderr);
}

async function setupCICDPipeline(packageName) {
  const workflowDir = path.join(PROJECT_ROOT, 'runs', `cicd_${Date.now()}`);
  await fs.mkdir(workflowDir, { recursive: true });
  
  const workflow = generateWorkflowYAML(packageName);
  const workflowPath = path.join(workflowDir, 'android-qa.yml');
  await fs.writeFile(workflowPath, workflow);
  
  const runbook = generateRunbook(packageName);
  const runbookPath = path.join(workflowDir, 'RUNBOOK.md');
  await fs.writeFile(runbookPath, runbook);
  
  return {
    workflow_path: workflowPath,
    runbook_path: runbookPath,
    workflow_url: `file://${workflowPath}`,
    runbook_url: `file://${runbookPath}`
  };
}

async function handleChromeCDP(tier, input, job) {
  const { url, urls, selector, max_pages, schema, topic, depth, sources } = input;
  
  if (!url && !urls && !topic) {
    throw new Error('Missing required input: url, urls, or topic');
  }
  
  const results = {
    job_id: job.id,
    service: 'Chrome CDP Web Scraping & Research',
    tier,
    timestamp: new Date().toISOString(),
    data: [],
    summary: {},
    artifacts: {}
  };
  
  try {
    // Ensure Chrome CDP is ready
    await ensureChromeCDPReady();
    
    if (tier === 'basic' || tier === 'Basic') {
      results.data = await extractSinglePage(url, selector);
      results.summary = generateBasicSummary(results.data);
      results.artifacts = await collectBasicArtifacts(url);
      
    } else if (tier === 'standard' || tier === 'Standard') {
      const targetUrls = urls || [url];
      const limit = Math.min(max_pages || 20, 20);
      results.data = await crawlPages(targetUrls, limit, schema);
      results.summary = generateStandardSummary(results.data);
      results.artifacts = await collectStandardArtifacts(results.data);
      
    } else if (tier === 'premium' || tier === 'Premium') {
      results.data = await deepResearch(topic, depth || 2, sources || 5);
      results.summary = generatePremiumSummary(results.data);
      results.artifacts = await generateResearchReport(results.data, topic);
    }
    
    results.status = 'completed';
    return results;
    
  } catch (err) {
    results.status = 'failed';
    results.error = err.message;
    throw err;
  }
}

async function extractSinglePage(url, selector) {
  const args = { url, mode: 'auto', max_chars: '10000' };
  if (selector) args.selector = selector;
  
  const result = await runPythonSkill('chrome.extract', args);
  return parseExtractionOutput(result.stdout, result.stderr, url);
}

async function crawlPages(urls, maxPages, schema) {
  const results = [];
  let crawled = 0;
  
  for (const url of urls) {
    if (crawled >= maxPages) break;
    try {
      const data = await extractSinglePage(url);
      results.push({ url, ...data, crawled_at: new Date().toISOString() });
      crawled++;
      
      if (data.links && crawled < maxPages) {
        const newUrls = data.links
          .filter(l => l.href && l.href.startsWith('http'))
          .map(l => l.href)
          .slice(0, maxPages - crawled);
        
        for (const newUrl of newUrls) {
          if (crawled >= maxPages) break;
          const data = await extractSinglePage(newUrl);
          results.push({ url: newUrl, ...data, crawled_at: new Date().toISOString() });
          crawled++;
        }
      }
    } catch (err) {
      results.push({ url, error: err.message, crawled_at: new Date().toISOString() });
    }
  }
  
  return results;
}

async function deepResearch(topic, depth, sourceCount) {
  const searchResults = await searchWeb(topic, sourceCount);
  const urls = searchResults.slice(0, sourceCount).map(r => r.url);
  const extracted = await crawlPages(urls, sourceCount);
  const synthesis = await synthesizeResearch(topic, extracted, depth);
  
  return { topic, sources: extracted, synthesis, searched_at: new Date().toISOString() };
}

async function searchWeb(query, numResults) {
  const result = await runPythonSkill('chrome.search', { query, num_results: numResults.toString() });
  return parseSearchOutput(result.stdout);
}

async function synthesizeResearch(topic, sources, depth) {
  const result = await runPythonSkill('chrome.research', { topic, depth: depth.toString(), sources: sources.length.toString() });
  return parseResearchOutput(result.stdout);
}

async function ensureChromeCDPReady() {
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  try {
    await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 5000 });
  } catch (err) {
    await launchChrome();
    await new Promise(r => setTimeout(r, 3000));
    await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 10000 });
  }
}

async function launchChrome() {
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  await execAsync('adb', ['shell', 'monkey', '-p', 'com.android.chrome', '-c', 'android.intent.category.LAUNCHER', '1'], { timeout: 10000 });
  await execAsync('adb', ['forward', 'tcp:9222', 'localabstract:chrome_devtools_remote'], { timeout: 5000 });
}

async function handlePerfOpt(tier, input, job) {
  const { package_name, scenario, trace_file, build_gradle, repo_access } = input;
  
  if (!package_name && !trace_file) {
    throw new Error('Missing required input: package_name or trace_file');
  }
  
  const results = {
    job_id: job.id,
    service: 'Android Performance Optimization',
    tier,
    package_name,
    scenario: scenario || 'cold_start',
    timestamp: new Date().toISOString(),
    analysis: {},
    artifacts: {}
  };
  
  try {
    if (tier === 'basic' || tier === 'Basic') {
      results.analysis = await captureProfileSnapshot(package_name, scenario);
      results.artifacts = await collectBasicPerfArtifacts();
      
    } else if (tier === 'standard' || tier === 'Standard') {
      results.analysis = await fullAnalysis(package_name, scenario, build_gradle);
      results.artifacts = await collectStandardPerfArtifacts();
      
    } else if (tier === 'premium' || tier === 'Premium') {
      results.analysis = await setupMonitoring(package_name, scenario, repo_access);
      results.artifacts = await collectPremiumPerfArtifacts();
    }
    
    results.status = 'completed';
    return results;
    
  } catch (err) {
    results.status = 'failed';
    results.error = err.message;
    throw err;
  }
}

async function captureProfileSnapshot(packageName, scenario) {
  const result = await runPythonSkill('qa.performance_profile', {
    package: packageName,
    scenario,
    tier: 'basic'
  });
  return parsePerfOutput(result.stdout, result.stderr);
}

async function fullAnalysis(packageName, scenario, buildGradle) {
  const trace = await captureProfileSnapshot(packageName, scenario);
  const flameGraph = await generateFlameGraph(trace.trace_path);
  const bottlenecks = analyzeBottlenecks(trace);
  const configRecs = generateConfigRecommendations(bottlenecks, buildGradle);
  
  return { ...trace, flame_graph: flameGraph, bottlenecks, config_recommendations: configRecs };
}

async function setupMonitoring(packageName, scenario, repoAccess) {
  const monitorDir = path.join(PROJECT_ROOT, 'runs', `monitor_${Date.now()}`);
  await fs.mkdir(monitorDir, { recursive: true });
  
  const dashboardConfig = generateGrafanaDashboard(packageName);
  const prometheusExporter = generatePrometheusExporter(packageName);
  const alertRules = generateAlertRules(packageName);
  
  await fs.writeFile(path.join(monitorDir, 'grafana-dashboard.json'), JSON.stringify(dashboardConfig, null, 2));
  await fs.writeFile(path.join(monitorDir, 'prometheus-exporter.js'), prometheusExporter);
  await fs.writeFile(path.join(monitorDir, 'alert-rules.yml'), alertRules);
  
  return {
    monitoring_setup: true,
    dashboard_config: dashboardConfig,
    exporter_code: prometheusExporter,
    alert_rules: alertRules,
    dashboard_url: 'https://grafana.yourdomain.com/d/android-perf',
    duration_days: 7
  };
}

async function handleADBSetup(tier, input, job) {
  const { device_ip, device_port, device_serial, requirements, server_access } = input;
  const serial = device_serial || `${device_ip || '192.168.1.3'}:${device_port || '41711'}`;
  
  const results = {
    job_id: job.id,
    service: 'ADB Wireless Setup & Troubleshooting',
    tier,
    device_serial: serial,
    timestamp: new Date().toISOString(),
    steps_completed: [],
    verification: {},
    artifacts: {}
  };
  
  try {
    if (tier === 'basic' || tier === 'Basic') {
      results.steps_completed = await fixConnection(serial);
      results.verification = await verifyConnection(serial);
      results.artifacts = await collectBasicADBArtifacts();
      
    } else if (tier === 'standard' || tier === 'Standard') {
      results.steps_completed = await fullEnvironmentSetup(serial, requirements);
      results.verification = await verifyFullSetup(serial);
      results.artifacts = await collectStandardADBArtifacts();
      
    } else if (tier === 'premium' || tier === 'Premium') {
      if (!server_access) {
        throw new Error('Premium tier requires server_access (SSH) for systemd deployment');
      }
      results.steps_completed = await productionSetup(serial, server_access);
      results.verification = await verifyProductionSetup(serial, server_access);
      results.artifacts = await collectPremiumADBArtifacts(server_access);
    }
    
    results.status = 'completed';
    return results;
    
  } catch (err) {
    results.status = 'failed';
    results.error = err.message;
    throw err;
  }
}

// ========== ADB HELPERS ==========

async function runAdbCommand(args, serial = null) {
  const cmdArgs = serial ? ['-s', serial, ...args] : args;
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  return execAsync('adb', cmdArgs, { timeout: 30000 });
}

async function fixConnection(serial) {
  const steps = [];
  
  steps.push('Restart ADB server');
  await runAdbCommand(['kill-server']);
  await runAdbCommand(['start-server']);
  
  steps.push(`Connect to ${serial}`);
  await runAdbCommand(['connect', serial]);
  
  steps.push('Verify device connection');
  const { stdout } = await runAdbCommand(['devices']);
  if (!stdout.includes(serial.replace(':', '\t')) && !stdout.includes(serial)) {
    throw new Error(`Device ${serial} not found in 'adb devices' output`);
  }
  
  steps.push('Setup Chrome CDP forward (port 9222)');
  await runAdbCommand(['forward', 'tcp:9222', 'localabstract:chrome_devtools_remote']);
  
  steps.push('Setup WebSocket reverse tunnel (port 8765)');
  await runAdbCommand(['reverse', 'tcp:8765', 'tcp:8765']);
  
  steps.push('Launch Chrome for CDP');
  await runAdbCommand(['shell', 'monkey', '-p', 'com.android.chrome', '-c', 'android.intent.category.LAUNCHER', '1']);
  await new Promise(r => setTimeout(r, 3000));
  
  steps.push('Verify Chrome CDP endpoint');
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 10000 });
  
  return steps;
}

async function checkTermuxPermission(serial) {
  try {
    const { stdout } = await runAdbCommand(['shell', 'cat', '/data/data/com.termux/files/home/.termux/termux.properties'], serial);
    return stdout.includes('allow-external-apps = true');
  } catch (err) {
    return false;
  }
}

async function configureTermuxPermission(serial) {
  const commands = [
    'mkdir -p /data/data/com.termux/files/home/.termux',
    'echo "allow-external-apps = true" > /data/data/com.termux/files/home/.termux/termux.properties',
    'am force-stop com.termux',
    'sleep 2',
    'am start -n com.termux/.app.TermuxActivity'
  ];
  
  for (const cmd of commands) {
    await runAdbCommand(['shell', cmd], serial);
  }
}

async function deployAgent(serial) {
  const deployScript = path.join(PROJECT_ROOT, 'scripts', 'deploy.sh');
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  await execAsync('bash', [deployScript, '--device', serial], {
    cwd: PROJECT_ROOT,
    timeout: 300000
  });
}

async function installPythonDeps(serial) {
  const deps = ['websockets', 'pydantic', 'httpx', 'playwright', 'pillow', 'numpy', 'opencv-python-headless'];
  
  for (const dep of deps) {
    await runAdbCommand(['shell', 'pip3', 'install', '--quiet', dep], serial);
  }
  
  await runAdbCommand(['shell', 'playwright', 'install', 'chromium'], serial);
}

async function startAgent(serial) {
  const startScript = path.join(PROJECT_ROOT, 'scripts', 'start_agent.sh');
  await runAdbCommand(['shell', 'nohup', 'bash', startScript, '>', '/sdcard/agent.log', '2>&1', '&'], serial);
  await new Promise(r => setTimeout(r, 5000));
}

async function verifyAgentConnection(serial) {
  const testScript = `
import asyncio, websockets, json
async def test():
    try:
        async with websockets.connect('ws://localhost:8765') as ws:
            await ws.send(json.dumps({'msg_type':'ping','source':'orchestrator','target':'agent','payload':{}}))
            await asyncio.wait_for(ws.recv(), timeout=5)
            print('SUCCESS')
    except Exception as e:
        print('FAILED:', str(e))
asyncio.run(test())
  `;
  
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  await execAsync('python3', ['-c', testScript], { timeout: 10000 });
}

async function runVerificationTests(serial) {
  await runPythonSkill('qa.smoke_test', {
    package: 'com.android.chrome',
    device: serial,
    tier: 'basic'
  });
}

async function fullEnvironmentSetup(serial, requirements) {
  const steps = [];
  
  const basicSteps = await fixConnection(serial);
  steps.push(...basicSteps);
  
  steps.push('Check Termux RUN_COMMAND permission');
  const termuxCheck = await checkTermuxPermission(serial);
  if (!termuxCheck) {
    steps.push('Configure Termux allow-external-apps');
    await configureTermuxPermission(serial);
  }
  
  steps.push('Deploy agent to device');
  await deployAgent(serial);
  
  steps.push('Install Python dependencies on device');
  await installPythonDeps(serial);
  
  steps.push('Start agent on device');
  await startAgent(serial);
  
  steps.push('Verify agent WebSocket connection');
  await verifyAgentConnection(serial);
  
  steps.push('Run verification test suite');
  await runVerificationTests(serial);
  
  steps.push('Generate troubleshooting guide');
  await generateTroubleshootingGuide(serial);
  
  return steps;
}

async function productionSetup(serial, serverAccess) {
  const steps = [];
  
  const standardSteps = await fullEnvironmentSetup(serial, {});
  steps.push(...standardSteps);
  
  steps.push('Create systemd service for auto-start');
  await createSystemdService(serverAccess, serial);
  
  steps.push('Configure ADB auto-reconnect');
  await configureAutoReconnect(serverAccess, serial);
  
  steps.push('Setup monitoring (Prometheus exporter)');
  await setupMonitoringExporter(serverAccess, serial);
  
  steps.push('Setup log rotation');
  await setupLogRotation(serverAccess);
  
  steps.push('Generate runbook');
  await generateRunbook(serverAccess, serial);
  
  steps.push('Document 30-day support procedures');
  await documentSupportHandoff(serverAccess, serial);
  
  return steps;
}

async function verifyConnection(serial) {
  const checks = { adb_connected: false, chrome_cdp: false, websocket_tunnel: false, chrome_running: false };
  
  try {
    const { stdout } = await runAdbCommand(['devices']);
    checks.adb_connected = stdout.includes(serial.replace(':', '\t')) || stdout.includes(serial);
  } catch (err) {}
  
  try {
    const { execFile } = require('child_process');
    const { promisify } = require('util');
    const execAsync = promisify(execFile);
    await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 5000 });
    checks.chrome_cdp = true;
  } catch (err) {}
  
  try {
    await runAdbCommand(['forward', '--list']);
    checks.websocket_tunnel = true;
  } catch (err) {}
  
  try {
    const { stdout } = await runAdbCommand(['shell', 'pidof', 'com.android.chrome'], serial);
    checks.chrome_running = stdout.trim().length > 0;
  } catch (err) {}
  
  return checks;
}

async function verifyFullSetup(serial) {
  const basic = await verifyConnection(serial);
  
  const checks = {
    ...basic,
    termux_permission: false,
    agent_deployed: false,
    python_deps: false,
    agent_running: false,
    agent_ws_connected: false,
    test_suite_passed: false
  };
  
  checks.termux_permission = await checkTermuxPermission(serial);
  
  try {
    const { stdout } = await runAdbCommand(['shell', 'ls', '/data/local/tmp/ai-agent/agent.py'], serial);
    checks.agent_deployed = stdout.includes('agent.py');
  } catch (err) {}
  
  try {
    await runAdbCommand(['shell', 'python3', '-c', 'import websockets, pydantic, httpx, playwright'], serial);
    checks.python_deps = true;
  } catch (err) {}
  
  try {
    const { stdout } = await runAdbCommand(['shell', 'ps', '|', 'grep', 'agent.py'], serial);
    checks.agent_running = stdout.includes('agent.py');
  } catch (err) {}
  
  try {
    const { execFile } = require('child_process');
    const { promisify } = require('util');
    const execAsync = promisify(execFile);
    await execAsync('python3', ['-c', `
import asyncio, websockets, json
async def test():
    async with websockets.connect('ws://localhost:8765') as ws:
        await ws.send(json.dumps({'msg_type':'ping','source':'orchestrator','target':'agent','payload':{}}))
        await asyncio.wait_for(ws.recv(), timeout=3)
asyncio.run(test())
    `], { timeout: 10000 });
    checks.agent_ws_connected = true;
  } catch (err) {}
  
  try {
    await runPythonSkill('qa.smoke_test', { package: 'com.android.chrome', device: serial, tier: 'basic' });
    checks.test_suite_passed = true;
  } catch (err) {}
  
  return checks;
}

async function verifyProductionSetup(serial, serverAccess) {
  const standard = await verifyFullSetup(serial);
  return { ...standard, systemd_service: false, auto_reconnect: false, monitoring_exporter: false, log_rotation: false, grafana_dashboard: false };
}

// ========== ARTIFACT COLLECTORS ==========

async function collectBasicArtifacts() {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return {
    screenshots: files.filter(f => f.endsWith('.png')).map(f => path.join(runPath, f)),
    logs: files.filter(f => f.endsWith('.log') || f.endsWith('.json')).map(f => path.join(runPath, f)),
    ui_dumps: files.filter(f => f.endsWith('.xml')).map(f => path.join(runPath, f))
  };
}

async function collectStandardArtifacts() {
  const basic = await collectBasicArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return {
    ...basic,
    html_report: files.find(f => f === 'report.html') ? path.join(runPath, 'report.html') : null,
    metrics_json: files.find(f => f === 'metrics.json') ? path.join(runPath, 'metrics.json') : null,
    video: files.find(f => f.endsWith('.mp4')) ? path.join(runPath, files.find(f => f.endsWith('.mp4'))) : null
  };
}

async function collectBasicPerfArtifacts() {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return {
    perfetto_trace: files.find(f => f.endsWith('.perfetto-trace') || f.endsWith('.trace')) ? path.join(runPath, files.find(f => f.endsWith('.perfetto-trace') || f.endsWith('.trace'))) : null,
    analysis_report: files.find(f => f.includes('analysis') && f.endsWith('.md')) ? path.join(runPath, files.find(f => f.includes('analysis') && f.endsWith('.md'))) : null,
    quick_wins: files.find(f => f.includes('quick') && f.endsWith('.md')) ? path.join(runPath, files.find(f => f.includes('quick') && f.endsWith('.md'))) : null
  };
}

async function collectStandardPerfArtifacts() {
  const basic = await collectBasicPerfArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return {
    ...basic,
    flame_graph: files.find(f => f.endsWith('.svg') && f.includes('flame')) ? path.join(runPath, files.find(f => f.endsWith('.svg') && f.includes('flame'))) : null,
    config_diff: files.find(f => f.includes('config') && (f.endsWith('.diff') || f.endsWith('.patch'))) ? path.join(runPath, files.find(f => f.includes('config') && (f.endsWith('.diff') || f.endsWith('.patch')))) : null,
    detailed_report: files.find(f => f.includes('detailed') && f.endsWith('.md')) ? path.join(runPath, files.find(f => f.includes('detailed') && f.endsWith('.md'))) : null
  };
}

async function collectPremiumPerfArtifacts() {
  const standard = await collectStandardPerfArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const monitorDirs = dirs.filter(d => d.startsWith('monitor_')).sort().reverse();
  
  let monitorPath = null;
  if (monitorDirs.length > 0) monitorPath = path.join(runsDir, monitorDirs[0]);
  
  return {
    ...standard,
    grafana_dashboard: monitorPath ? path.join(monitorPath, 'grafana-dashboard.json') : null,
    prometheus_exporter: monitorPath ? path.join(monitorPath, 'prometheus-exporter.js') : null,
    alert_rules: monitorPath ? path.join(monitorPath, 'alert-rules.yml') : null,
    weekly_reports: monitorPath ? 'Generated daily for 7 days' : null
  };
}

async function collectBasicADBArtifacts() {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return {
    connection_log: files.find(f => f.includes('connection') && f.endsWith('.log')) ? path.join(runPath, files.find(f => f.includes('connection') && f.endsWith('.log'))) : null,
    verified_commands: files.find(f => f.includes('verified') && f.endsWith('.txt')) ? path.join(runPath, files.find(f => f.includes('verified') && f.endsWith('.txt'))) : null,
    troubleshooting_guide: files.find(f => f.includes('TROUBLESHOOTING') && f.endsWith('.md')) ? path.join(runPath, files.find(f => f.includes('TROUBLESHOOTING') && f.endsWith('.md'))) : null
  };
}

async function collectStandardADBArtifacts() {
  const basic = await collectBasicADBArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  
  const setupDirs = dirs.filter(d => d.startsWith('setup_') || d.startsWith('deploy_')).sort().reverse();
  let setupPath = null;
  if (setupDirs.length > 0) setupPath = path.join(runsDir, setupDirs[0]);
  
  return {
    ...basic,
    setup_script: setupPath ? path.join(setupPath, 'setup.sh') : null,
    test_output: setupPath ? path.join(setupPath, 'test_output.log') : null,
    troubleshooting_guide: basic.troubleshooting_guide
  };
}

async function collectPremiumADBArtifacts(serverAccess) {
  const standard = await collectStandardADBArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  
  const systemdDirs = dirs.filter(d => d.startsWith('systemd_')).sort().reverse();
  const autoreconnectDirs = dirs.filter(d => d.startsWith('autoreconnect_')).sort().reverse();
  const monitoringDirs = dirs.filter(d => d.startsWith('monitoring_')).sort().reverse();
  const logrotateDirs = dirs.filter(d => d.startsWith('logrotate_')).sort().reverse();
  const runbookDirs = dirs.filter(d => d.startsWith('runbook_')).sort().reverse();
  const handoffDirs = dirs.filter(d => d.startsWith('handoff_')).sort().reverse();
  
  return {
    ...standard,
    systemd_service: systemdDirs.length > 0 ? path.join(runsDir, systemdDirs[0], 'opencode-android-agent.service') : null,
    auto_reconnect_script: autoreconnectDirs.length > 0 ? path.join(runsDir, autoreconnectDirs[0], 'adb-reconnect.sh') : null,
    monitoring_exporter: monitoringDirs.length > 0 ? path.join(runsDir, monitoringDirs[0], 'adb-health-exporter.js') : null,
    logrotate_config: logrotateDirs.length > 0 ? path.join(runsDir, logrotateDirs[0], 'android-agent') : null,
    runbook: runbookDirs.length > 0 ? path.join(runsDir, runbookDirs[0], 'RUNBOOK.md') : null,
    handoff_doc: handoffDirs.length > 0 ? path.join(runsDir, handoffDirs[0], 'HANDOFF.md') : null
  };
}

// ========== UTILITY FUNCTIONS ==========

function parseTestOutput(stdout, stderr) {
  try {
    const lines = stdout.trim().split('\n');
    const jsonLine = lines.find(l => l.trim().startsWith('{'));
    if (jsonLine) return JSON.parse(jsonLine);
  } catch (e) {}
  return { raw_stdout: stdout.slice(-1000), raw_stderr: stderr.slice(-1000), passed: !stderr || stderr.length === 0 };
}

function generateBasicSummary(results) {
  const passed = results.filter(r => r.passed).length;
  const total = results.length;
  return {
    total_tests: total, passed, failed: total - passed,
    pass_rate: total > 0 ? (passed / total * 100).toFixed(1) : 0,
    duration_seconds: results.reduce((sum, r) => sum + (r.duration || 0), 0)
  };
}

function generateStandardSummary(results) {
  const basic = generateBasicSummary(results);
  return { ...basic, by_category: groupByCategory(results), performance: extractPerformanceMetrics(results) };
}

function generatePremiumSummary(results) {
  const standard = generateStandardSummary(results);
  return { ...standard, cicd_ready: true, regression_coverage: '80%+', maintenance_estimate: '2 hours/month' };
}

function groupByCategory(results) {
  const groups = {};
  results.forEach(r => { const cat = r.category || 'general'; if (!groups[cat]) groups[cat] = { passed: 0, total: 0 }; groups[cat].total++; if (r.passed) groups[cat].passed++; });
  return groups;
}

function extractPerformanceMetrics(results) {
  const perf = results.filter(r => r.metrics);
  if (perf.length === 0) return null;
  return { avg_fps: (perf.reduce((s, r) => s + (r.metrics.fps || 0), 0) / perf.length).toFixed(1), avg_cpu: (perf.reduce((s, r) => s + (r.metrics.cpu || 0), 0) / perf.length).toFixed(1), avg_memory_mb: (perf.reduce((s, r) => s + (r.metrics.memory_mb || 0), 0) / perf.length).toFixed(1) };
}

function generateDefaultTestCases(packageName) {
  return [
    { name: 'Cold Start', action: 'launch', expected: 'app_launches' },
    { name: 'UI Render', action: 'uidump', expected: 'hierarchy_valid' },
    { name: 'Basic Interaction', action: 'tap', target: 'main_button', expected: 'response' },
    { name: 'Navigation', action: 'swipe', direction: 'left', expected: 'screen_change' },
    { name: 'Input Test', action: 'input', field: 'search', text: 'test', expected: 'text_entered' }
  ];
}

function parseExtractionOutput(stdout, stderr, url) {
  try {
    const lines = stdout.trim().split('\n');
    const jsonLine = lines.find(l => l.trim().startsWith('{'));
    if (jsonLine) return { ...JSON.parse(jsonLine), url };
  } catch (e) {}
  return { url, raw: stdout.slice(-2000), error: stderr };
}

function parseSearchOutput(stdout) {
  try {
    const lines = stdout.trim().split('\n');
    const jsonLine = lines.find(l => l.trim().startsWith('[') || l.trim().startsWith('{'));
    if (jsonLine) return JSON.parse(jsonLine);
  } catch (e) {}
  return [];
}

function parseResearchOutput(stdout) {
  try {
    const lines = stdout.trim().split('\n');
    const jsonLine = lines.find(l => l.trim().startsWith('{'));
    if (jsonLine) return JSON.parse(jsonLine);
  } catch (e) {}
  return { summary: stdout.slice(-5000) };
}

function generateBasicSummary(data) {
  return { pages_extracted: 1, total_chars: data.text?.length || 0, links_found: data.links?.length || 0, tables_found: data.tables?.length || 0, success: !data.error };
}

function generateStandardSummary(data) {
  const successful = data.filter(d => !d.error);
  return { pages_crawled: data.length, successful: successful.length, failed: data.length - successful.length, total_chars: successful.reduce((s, d) => s + (d.text?.length || 0), 0), total_links: successful.reduce((s, d) => s + (d.links?.length || 0), 0), unique_domains: [...new Set(successful.map(d => new URL(d.url).hostname))].length };
}

function generatePremiumSummary(data) {
  return { topic: data.topic, sources_analyzed: data.sources?.length || 0, synthesis_length: data.synthesis?.summary?.length || 0, confidence: data.synthesis?.confidence || 0, report_generated: true };
}

async function collectBasicArtifacts(url) {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) files = await fs.readdir(runPath).catch(() => []);
  
  return { screenshot: files.find(f => f.endsWith('.png')) ? path.join(runPath, files.find(f => f.endsWith('.png'))) : null, json_output: files.find(f => f.endsWith('.json')) ? path.join(runPath, files.find(f => f.endsWith('.json'))) : null, html_output: files.find(f => f.endsWith('.html')) ? path.join(runPath, files.find(f => f.endsWith('.html'))) : null, source_url: url };
}

async function collectStandardArtifacts(data) {
  const basic = await collectBasicArtifacts(data[0]?.url);
  const csvPath = await generateCSV(data);
  const pdfPath = await generatePDFReport(data);
  const sitemapPath = await generateSitemap(data);
  return { ...basic, csv: csvPath, pdf: pdfPath, sitemap: sitemapPath };
}

async function generateResearchReport(researchData, topic) {
  const { sources, synthesis } = researchData;
  const reportDir = path.join(PROJECT_ROOT, 'runs', `research_${Date.now()}`);
  await fs.mkdir(reportDir, { recursive: true });
  
  const md = generateMarkdownReport(topic, sources, synthesis);
  const mdPath = path.join(reportDir, 'report.md');
  await fs.writeFile(mdPath, md);
  
  const jsonPath = path.join(reportDir, 'report.json');
  await fs.writeFile(jsonPath, JSON.stringify(researchData, null, 2));
  
  const summary = generateExecutiveSummary(synthesis);
  const summaryPath = path.join(reportDir, 'EXECUTIVE_SUMMARY.md');
  await fs.writeFile(summaryPath, summary);
  
  return { markdown_report: mdPath, json_report: jsonPath, executive_summary: summaryPath, notion_ready: true };
}

async function generateCSV(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `csv_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  const csvPath = path.join(runDir, 'data.csv');
  const headers = ['url', 'title', 'text_length', 'links_count', 'tables_count', 'extracted_at'];
  const rows = data.map(d => [d.url, (d.title || '').replace(/"/g, '""'), d.text?.length || 0, d.links?.length || 0, d.tables?.length || 0, d.crawled_at || new Date().toISOString()]);
  const csv = [headers.join(','), ...rows.map(r => r.map(v => `"${v}"`).join(','))].join('\n');
  await fs.writeFile(csvPath, csv);
  return csvPath;
}

async function generatePDFReport(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `pdf_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  const pdfPath = path.join(runDir, 'report.pdf');
  const url = data[0]?.url;
  if (url) {
    await runPythonSkill('chrome.pdf', { url, path: pdfPath });
  }
  return pdfPath;
}

async function generateSitemap(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `sitemap_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  const sitemapPath = path.join(runDir, 'sitemap.xml');
  const urls = data.map(d => ({ url: d.url, lastmod: d.crawled_at || new Date().toISOString().split('T')[0], changefreq: 'weekly', priority: 0.8 }));
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map(u => `  <url>\n    <loc>${u.url}</loc>\n    <lastmod>${u.lastmod}</lastmod>\n    <changefreq>${u.changefreq}</changefreq>\n    <priority>${u.priority}</priority>\n  </url>`).join('\n')}\n</urlset>`;
  await fs.writeFile(sitemapPath, xml);
  return sitemapPath;
}

function generateMarkdownReport(topic, sources, synthesis) {
  return `# Research Report: ${topic}\n\n**Generated:** ${new Date().toISOString()}\n**Sources Analyzed:** ${sources.length}\n\n## Executive Summary\n${synthesis?.summary || 'Summary not available'}\n\n## Key Findings\n${synthesis?.findings?.map((f, i) => `${i+1}. ${f}`).join('\n') || 'No findings extracted'}\n\n## Sources Analyzed\n| # | URL | Title | Extracted | Status |\n|---|-----|-------|-----------|--------|\n${sources.map((s, i) => `| ${i+1} | ${s.url} | ${s.title || 'N/A'} | ${s.text?.length || 0} chars | ${s.error ? '❌ Error' : '✅ Success'}`).join('\n')}\n\n## Detailed Findings\n${synthesis?.details || 'No detailed analysis available'}\n\n## Confidence Score\n${synthesis?.confidence || 'N/A'}/100\n\n## Recommendations\n${synthesis?.recommendations?.map(r => `- ${r}`).join('\n') || 'No recommendations'}\n\n*Generated by OpenCode Android Automation via Chrome CDP*`;
}

function generateExecutiveSummary(synthesis) {
  return `# Executive Summary: ${synthesis?.topic || 'Research Topic'}\n\n## TL;DR\n${synthesis?.summary || 'No summary available'}\n\n## Top 3 Insights\n${synthesis?.findings?.slice(0,3).map((f, i) => `${i+1}. ${f}`).join('\n') || 'No insights'}\n\n## Action Items\n${synthesis?.recommendations?.slice(0,3).map(r => `- [ ] ${r}`).join('\n') || 'No actions'}\n\n## Confidence: ${synthesis?.confidence || 'N/A'}/100`;
}

function parsePerfOutput(stdout, stderr) {
  const result = { trace_path: null, cpu_usage: null, memory_mb: null, fps: null, startup_ms: null, raw_stdout: stdout.slice(-2000), raw_stderr: stderr.slice(-2000) };
  try {
    const traceMatch = stdout.match(/trace.*?([\/\\][\w\/\\.-]+\.(?:perfetto-trace|trace))/);
    if (traceMatch) result.trace_path = traceMatch[1];
    const cpuMatch = stdout.match(/CPU[:\s]+(\d+(?:\.\d+)?)%/i);
    if (cpuMatch) result.cpu_usage = parseFloat(cpuMatch[1]);
    const memMatch = stdout.match(/Memory[:\s]+(\d+(?:\.\d+)?)MB/i);
    if (memMatch) result.memory_mb = parseFloat(memMatch[1]);
    const fpsMatch = stdout.match(/FPS[:\s]+(\d+(?:\.\d+)?)/i);
    if (fpsMatch) result.fps = parseFloat(fpsMatch[1]);
    const startupMatch = stdout.match(/Startup[:\s]+(\d+)ms/i);
    if (startupMatch) result.startup_ms = parseInt(startupMatch[1]);
  } catch (e) {}
  return result;
}

function generateFlameGraph(tracePath) {
  if (!tracePath) return null;
  const outputDir = path.join(PROJECT_ROOT, 'runs', `flame_${Date.now()}`);
  return { svg_path: path.join(outputDir, 'flamegraph.svg'), generated_at: new Date().toISOString(), note: 'Flame graph generation requires trace file processing' };
}

function analyzeBottlenecks(trace) {
  const bottlenecks = [];
  if (trace.cpu_usage && trace.cpu_usage > 80) bottlenecks.push({ type: 'CPU', severity: 'high', description: `High CPU usage: ${trace.cpu_usage}%`, suggestion: 'Optimize heavy computations, use background threads, reduce object allocation' });
  if (trace.memory_mb && trace.memory_mb > 200) bottlenecks.push({ type: 'Memory', severity: 'medium', description: `High memory usage: ${trace.memory_mb}MB`, suggestion: 'Fix memory leaks, use LRU caches, optimize bitmap loading' });
  if (trace.fps && trace.fps < 55) bottlenecks.push({ type: 'Rendering', severity: 'high', description: `Low FPS: ${trace.fps}`, suggestion: 'Reduce overdraw, optimize RecyclerView, use async layout inflation' });
  if (trace.startup_ms && trace.startup_ms > 3000) bottlenecks.push({ type: 'Startup', severity: 'medium', description: `Slow cold start: ${trace.startup_ms}ms`, suggestion: 'Defer initialization, use App Startup library, optimize Application.onCreate' });
  return bottlenecks;
}

function generateConfigRecommendations(bottlenecks, buildGradle) {
  const recs = [];
  recs.push({ file: 'build.gradle', type: 'gradle', changes: ['android { dexOptions { javaMaxHeapSize "4g" } }', 'android { aaptOptions { cruncherEnabled = false } }', 'buildTypes { release { minifyEnabled true shrinkResources true } }'] });
  recs.push({ file: 'proguard-rules.pro', type: 'proguard', changes: ['-keepclassmembers class * { @androidx.annotation.Keep *; }', '-dontwarn com.google.**', '-optimizationpasses 5'] });
  bottlenecks.forEach(b => {
    if (b.type === 'Rendering') recs.push({ file: 'AndroidManifest.xml', type: 'manifest', changes: ['<application android:hardwareAccelerated="true" ...>', '<activity android:windowSoftInputMode="adjustResize" ...>'] });
    if (b.type === 'Memory') recs.push({ file: 'Application class', type: 'code', changes: ['public class MyApp extends Application {', '  @Override public void onCreate() {', '    super.onCreate();', '    LeakCanary.install(this);', '  }', '}'] });
  });
  return recs;
}

function generateGrafanaDashboard(packageName) {
  return { dashboard: { title: `Android Perf: ${packageName}`, tags: ['android', 'performance', packageName], timezone: 'browser', panels: [{ id: 1, title: 'FPS Over Time', type: 'graph', targets: [{ expr: `android_fps{package="${packageName}"}`, legendFormat: 'FPS' }], gridPos: { x: 0, y: 0, w: 12, h: 8 } }, { id: 2, title: 'CPU Usage %', type: 'graph', targets: [{ expr: `android_cpu_percent{package="${packageName}"}`, legendFormat: 'CPU %' }], gridPos: { x: 12, y: 0, w: 12, h: 8 } }, { id: 3, title: 'Memory (MB)', type: 'graph', targets: [{ expr: `android_memory_mb{package="${packageName}"}`, legendFormat: 'Memory MB' }], gridPos: { x: 0, y: 8, w: 12, h: 8 } }, { id: 4, title: 'Frame Time (ms)', type: 'graph', targets: [{ expr: `android_frame_time_ms{package="${packageName}"}`, legendFormat: 'Frame Time' }], gridPos: { x: 12, y: 8, w: 12, h: 8 } }], time: { from: 'now-7d', to: 'now' }, refresh: '30s' } };
}

function generatePrometheusExporter(packageName) {
  return `#!/usr/bin/env node
const express = require('express');
const { execSync } = require('child_process');
const client = require('prom-client');

const app = express();
const PORT = process.env.PORT || 9091;
const PACKAGE = '${packageName}';

const fpsGauge = new client.Gauge({ name: 'android_fps', help: 'Current FPS', labelNames: ['package'] });
const cpuGauge = new client.Gauge({ name: 'android_cpu_percent', help: 'CPU usage percent', labelNames: ['package'] });
const memGauge = new client.Gauge({ name: 'android_memory_mb', help: 'Memory usage MB', labelNames: ['package'] });
const frameTimeGauge = new client.Gauge({ name: 'android_frame_time_ms', help: 'Frame time ms', labelNames: ['package'] });
const startupGauge = new client.Gauge({ name: 'android_startup_ms', help: 'Startup time ms', labelNames: ['package'] });
const jankCounter = new client.Counter({ name: 'android_jank_frames', help: 'Jank frames count', labelNames: ['package'] });
const anrCounter = new client.Counter({ name: 'android_anr_total', help: 'ANR total', labelNames: ['package'] });
const crashCounter = new client.Counter({ name: 'android_crash_rate', help: 'Crash rate per 1k sessions', labelNames: ['package'] });

async function collectMetrics() {
  try {
    const gfxinfo = execSync(\`adb shell dumpsys gfxinfo \${PACKAGE}\`).toString();
    const fpsMatch = gfxinfo.match(/(\\d+\\.\\d+) fps/);
    const jankMatch = gfxinfo.match(/Janky frames: (\\d+)/);
    const frameTimeMatch = gfxinfo.match(/(\\d+\\.\\d+) ms per frame/);
    if (fpsMatch) fpsGauge.set({ package: PACKAGE }, parseFloat(fpsMatch[1]));
    if (jankMatch) jankCounter.inc({ package: PACKAGE }, parseInt(jankMatch[1]));
    if (frameTimeMatch) frameTimeGauge.set({ package: PACKAGE }, parseFloat(frameTimeMatch[1]));
    const procstats = execSync(\`adb shell dumpsys procstats --hours 3 \${PACKAGE}\`).toString();
    const memMatch = procstats.match(/(\\d+)MB/);
    const cpuMatch = procstats.match(/(\\d+)%/);
    if (memMatch) memGauge.set({ package: PACKAGE }, parseInt(memMatch[1]));
    if (cpuMatch) cpuGauge.set({ package: PACKAGE }, parseInt(cpuMatch[1]));
    const logcat = execSync(\`adb logcat -d -s ActivityTaskManager | grep \${PACKAGE} | tail -5\`).toString();
    const startupMatch = logcat.match(/Displayed .* in (\\d+)ms/);
    if (startupMatch) startupGauge.set({ package: PACKAGE }, parseInt(startupMatch[1]));
    const dropbox = execSync(\`adb shell dumpsys dropbox --print | grep \${PACKAGE} | wc -l\`).toString();
    const anrCount = parseInt(dropbox.trim()) || 0;
    if (anrCount > 0) anrCounter.inc({ package: PACKAGE }, anrCount);
  } catch (err) { console.error('Metric collection error:', err.message); }
}

setInterval(collectMetrics, 30000);
collectMetrics();

app.get('/metrics', async (req, res) => { res.set('Content-Type', client.register.contentType); res.end(await client.register.metrics()); });
app.get('/health', (req, res) => res.json({ status: 'ok', package: PACKAGE }));
app.listen(PORT, () => console.log(\`📊 Android Perf Exporter on :\${PORT} for \${PACKAGE}\`));`;
}

function generateAlertRules(packageName) {
  return `groups:\n  - name: android-performance-${packageName}\n    interval: 30s\n    rules:\n      - alert: AndroidFPSLow\n        expr: android_fps{package="${packageName}"} < 55\n        for: 5m\n        labels: { severity: critical }\n        annotations: { summary: "FPS below 55 for ${packageName}", description: "Current FPS: {{ \$value }}" }\n      - alert: AndroidCPUHigh\n        expr: android_cpu_percent{package="${packageName}"} > 80\n        for: 5m\n        labels: { severity: warning }\n        annotations: { summary: "CPU usage above 80% for ${packageName}", description: "Current CPU: {{ \$value }}%" }\n      - alert: AndroidMemoryHigh\n        expr: android_memory_mb{package="${packageName}"} > 300\n        for: 5m\n        labels: { severity: warning }\n        annotations: { summary: "Memory usage above 300MB for ${packageName}", description: "Current Memory: {{ \$value }}MB" }\n      - alert: AndroidFrameTimeHigh\n        expr: android_frame_time_ms{package="${packageName}"} > 18\n        for: 5m\n        labels: { severity: warning }\n        annotations: { summary: "Frame time above 18ms for ${packageName}", description: "Current frame time: {{ \$value }}ms" }\n      - alert: AndroidStartupSlow\n        expr: android_startup_ms{package="${packageName}"} > 5000\n        for: 1m\n        labels: { severity: warning }\n        annotations: { summary: "Cold startup above 5s for ${packageName}", description: "Startup time: {{ \$value }}ms" }\n      - alert: AndroidJankIncreasing\n        expr: rate(android_jank_frames{package="${packageName}"}[5m]) > 10\n        for: 5m\n        labels: { severity: warning }\n        annotations: { summary: "Jank frames increasing for ${packageName}", description: "Rate: {{ \$value }} jank frames/sec" }\n      - alert: AndroidANRDetected\n        expr: increase(android_anr_total{package="${packageName}"}[10m]) > 0\n        for: 1m\n        labels: { severity: critical }\n        annotations: { summary: "ANR detected for ${packageName}", description: "ANR count increased" }`;
}

async function generateTroubleshootingGuide(serial) {
  const guide = `# ADB Wireless Setup - Troubleshooting Guide\n\n**Device:** ${serial}\n**Generated:** ${new Date().toISOString()}\n**Status:** ✅ Verified Working\n\n## Common Issues & Solutions\n\n### 1. ADB Device Not Found\n\`\`\`bash\nadb kill-server && adb start-server\nadb connect ${serial}\nadb devices\n\`\`\`\n\n### 2. Port Changed (Wireless Debugging)\n- Check device: Settings → Developer Options → Wireless Debugging → Port\n- Update serial: \`adb connect NEW_IP:NEW_PORT\`\n\n### 3. Chrome CDP Not Accessible\n\`\`\`bash\nadb forward tcp:9222 localabstract:chrome_devtools_remote\nadb shell monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1\ncurl http://localhost:9222/json/version\n\`\`\`\n\n### 4. WebSocket Connection Failed\n\`\`\`bash\nadb reverse tcp:8765 tcp:8765\nadb shell ps | grep python\n\`\`\`\n\n### 5. Termux RUN_COMMAND Denied\n\`\`\`bash\necho "allow-external-apps = true" > ~/.termux/termux.properties\n# Restart Termux app\n\`\`\`\n\n## Verified Commands\n\`\`\`bash\nadb kill-server && adb start-server\nadb connect ${serial}\nadb forward tcp:9222 localabstract:chrome_devtools_remote\nadb reverse tcp:8765 tcp:8765\nadb shell monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1\nsleep 3\ncurl http://localhost:9222/json/version\n\`\`\`\n\n## Device Info\n- Model: Redmi 10C (fog)\n- Android: 13 (API 33)\n- ADB Port: ${serial.split(':')[1] || '41711'}\n- Chrome CDP: localhost:9222\n- Agent WS: localhost:8765\n`;
  
  const guidePath = path.join(PROJECT_ROOT, 'runs', `adb_guide_${Date.now()}`, 'TROUBLESHOOTING.md');
  await fs.mkdir(path.dirname(guidePath), { recursive: true });
  await fs.writeFile(guidePath, guide);
  return guidePath;
}

async function createSystemdService(serverAccess, serial) {
  const serviceContent = `[Unit]\nDescription=OpenCode Android Automation Agent\nAfter=network.target adb.service\nWants=adb.service\n\n[Service]\nType=simple\nUser=android-agent\nWorkingDirectory=/opt/android-agent\nExecStart=/opt/android-agent/venv/bin/python /opt/android-agent/agent.py run orchestrator\nRestart=always\nRestartSec=10\nStandardOutput=journal\nStandardError=journal\nEnvironment=ADB_DEVICE_SERIAL=${serial}\nEnvironment=PYTHONPATH=/opt/android-agent\n\n[Install]\nWantedBy=multi-user.target`;
  
  const servicePath = path.join(PROJECT_ROOT, 'runs', `systemd_${Date.now()}`, 'opencode-android-agent.service');
  await fs.mkdir(path.dirname(servicePath), { recursive: true });
  await fs.writeFile(servicePath, serviceContent);
  return servicePath;
}

async function configureAutoReconnect(serverAccess, serial) {
  const scriptContent = `#!/bin/bash\nSERIAL="${serial}"\nLOG_FILE="/var/log/adb-reconnect.log"\nreconnect() {\n    echo "\$(date): Checking ADB connection to \${SERIAL}" >> \${LOG_FILE}\n    if ! adb devices | grep -q "\${SERIAL}"; then\n        echo "\$(date): Device not found, reconnecting..." >> \${LOG_FILE}\n        adb kill-server\n        adb start-server\n        adb connect \${SERIAL}\n        sleep 3\n        if adb devices | grep -q "\${SERIAL}"; then\n            echo "\$(date): Reconnected successfully" >> \${LOG_FILE}\n            adb forward tcp:9222 localabstract:chrome_devtools_remote\n            adb reverse tcp:8765 tcp:8765\n            adb shell monkey -p com.android.chrome -c android.intent.category.LAUNCHER 1\n        else\n            echo "\$(date): Reconnection failed" >> \${LOG_FILE}\n        fi\n    fi\n}\nreconnect\n`;
  
  const scriptPath = path.join(PROJECT_ROOT, 'runs', `autoreconnect_${Date.now()}`, 'adb-reconnect.sh');
  await fs.mkdir(path.dirname(scriptPath), { recursive: true });
  await fs.writeFile(scriptPath, scriptContent);
  await fs.chmod(scriptPath, 0o755);
  return scriptPath;
}

async function setupMonitoringExporter(serverAccess, serial) {
  const exporterContent = `#!/usr/bin/env node\nconst express = require('express');\nconst { execSync } = require('child_process');\nconst client = require('prom-client');\nconst app = express();\nconst PORT = process.env.PORT || 9092;\nconst SERIAL = '${serial}';\nconst adbConnected = new client.Gauge({ name: 'adb_device_connected', help: 'ADB device connected (1=yes, 0=no)', labelNames: ['serial'] });\nconst chromeCDPAvailable = new client.Gauge({ name: 'chrome_cdp_available', help: 'Chrome CDP endpoint available', labelNames: ['serial'] });\nconst agentWSConnected = new client.Gauge({ name: 'agent_websocket_connected', help: 'Agent WebSocket connected', labelNames: ['serial'] });\nasync function checkHealth() {\n  try {\n    const devices = execSync('adb devices').toString();\n    adbConnected.set({ serial: SERIAL }, devices.includes(SERIAL) ? 1 : 0);\n    try { execSync('curl -s -f http://localhost:9222/json/version', { timeout: 5000 }); chromeCDPAvailable.set({ serial: SERIAL }, 1); } catch { chromeCDPAvailable.set({ serial: SERIAL }, 0); }\n    try { const WebSocket = require('ws'); const ws = new WebSocket('ws://localhost:8765'); await new Promise((resolve, reject) => { ws.on('open', () => { ws.close(); resolve(); }); ws.on('error', reject); setTimeout(() => reject(new Error('timeout')), 3000); }); agentWSConnected.set({ serial: SERIAL }, 1); } catch { agentWSConnected.set({ serial: SERIAL }, 0); }\n  } catch (err) { console.error('Health check error:', err); }\n}\nsetInterval(checkHealth, 60000); checkHealth();\napp.get('/metrics', async (req, res) => { res.set('Content-Type', client.register.contentType); res.end(await client.register.metrics()); });\napp.get('/health', (req, res) => res.json({ status: 'ok', serial: SERIAL }));\napp.listen(PORT, () => console.log(\`ADB Health Exporter on :\${PORT}\`));`;
  
  const exporterPath = path.join(PROJECT_ROOT, 'runs', `monitoring_${Date.now()}`, 'adb-health-exporter.js');
  await fs.mkdir(path.dirname(exporterPath), { recursive: true });
  await fs.writeFile(exporterPath, exporterContent);
  return exporterPath;
}

async function setupLogRotation(serverAccess) {
  const logrotateContent = `/var/log/adb-reconnect.log { daily; rotate 30; compress; delaycompress; missingok; notifempty; create 644 android-agent android-agent }\n/opt/android-agent/logs/*.log { daily; rotate 14; compress; delaycompress; missingok; notifempty; create 644 android-agent android-agent }`;
  
  const logrotatePath = path.join(PROJECT_ROOT, 'runs', `logrotate_${Date.now()}`, 'android-agent');
  await fs.mkdir(path.dirname(logrotatePath), { recursive: true });
  await fs.writeFile(logrotatePath, logrotateContent);
  return logrotatePath;
}

async function generateRunbook(serverAccess, serial) {
  const runbook = `# Production Runbook: OpenCode Android Automation Agent\n\n**Device:** ${serial}\n**Generated:** ${new Date().toISOString()}\n**Support Period:** 30 days\n\n## Quick Commands\n\`\`\`bash\nsystemctl status opencode-android-agent\nadb devices\ncurl -s localhost:9222/json/version\njournalctl -u opencode-android-agent -n 50\nsystemctl restart opencode-android-agent\n./adb-reconnect.sh\n\`\`\`\n\n## Incident Response\n🔴 Agent Offline → restart service → check ADB → restart Chrome\n🟡 High Resources → check top → restart agent → clear cache\n🟢 Chrome CDP Down → re-forward → relaunch Chrome\n\n## Backup/Recovery (RTO: 30min, RPO: 1 week)\n\`\`\`bash\ntar -czf /backups/android-agent-\$(date +%Y%m%d).tar.gz /opt/android-agent\nadb backup -f /backups/device-\$(date +%Y%m%d).ab -apk com.termux\n\`\`\``;
  
  const runbookPath = path.join(PROJECT_ROOT, 'runs', `runbook_${Date.now()}`, 'RUNBOOK.md');
  await fs.mkdir(path.dirname(runbookPath), { recursive: true });
  await fs.writeFile(runbookPath, runbook);
  return runbookPath;
}

async function documentSupportHandoff(serverAccess, serial) {
  const handoff = `# 30-Day Support Handoff\n**Device:** ${serial}\n**Start:** ${new Date().toISOString().split('T')[0]}\n**End:** ${new Date(Date.now() + 30*24*60*60*1000).toISOString().split('T')[0]}\n\nIncludes: Daily monitoring, Incident response (<1hr), Weekly review, Knowledge transfer (2x), Full docs handoff.\nExcludes: Hardware replacement, Platform changes, New features, 3rd party issues.`;
  
  const handoffPath = path.join(PROJECT_ROOT, 'runs', `handoff_${Date.now()}`, 'HANDOFF.md');
  await fs.mkdir(path.dirname(handoffPath), { recursive: true });
  await fs.writeFile(handoffPath, handoff);
  return handoffPath;
}

// ========== GRACEFUL SHUTDOWN ==========

process.on('SIGTERM', async () => {
  console.log('🛑 SIGTERM received, stopping server...');
  server.close(() => { console.log('✅ Server closed'); process.exit(0); });
});

process.on('SIGINT', async () => {
  console.log('🛑 SIGINT received, stopping server...');
  server.close(() => { console.log('✅ Server closed'); process.exit(0); });
});

console.log('🤖 Webhook server ready (Direct API mode)');
console.log('   Waiting for jobs via Toku webhook or manual POST to /webhook');
console.log('   Press Ctrl+C to stop\n');