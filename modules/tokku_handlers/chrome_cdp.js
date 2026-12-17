/**
 * Chrome CDP Web Scraping & Research Handler
 * Integrates with existing chrome_advanced skills
 */

const { execFile } = require('child_process');
const { promisify } = require('util');
const path = require('path');
const fs = require('fs').promises;

const execFileAsync = promisify(execFile);

const PROJECT_ROOT = '/home/itachi/android-automation';
const VENV_PYTHON = path.join(PROJECT_ROOT, 'venv', 'bin', 'python');
const AGENT_CLI = path.join(PROJECT_ROOT, 'agent.py');

/**
 * Handle Chrome CDP Scraping job
 * @param {string} tier - 'basic' | 'standard' | 'premium'
 * @param {Object} input - Job input parameters
 * @param {Object} job - Full job object
 * @returns {Object} Deliverable result
 */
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
    // Ensure Chrome is running with CDP enabled
    await ensureChromeCDPReady();
    
    if (tier === 'basic') {
      // Basic: Single page extraction
      results.data = await extractSinglePage(url, selector);
      results.summary = generateBasicSummary(results.data);
      results.artifacts = await collectBasicArtifacts(url);
      
    } else if (tier === 'standard') {
      // Standard: Multi-page crawl (max 20)
      const targetUrls = urls || [url];
      const limit = Math.min(max_pages || 20, 20);
      results.data = await crawlPages(targetUrls, limit, schema);
      results.summary = generateStandardSummary(results.data);
      results.artifacts = await collectStandardArtifacts(results.data);
      
    } else if (tier === 'premium') {
      // Premium: Deep research (search → extract → synthesize)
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

/**
 * Extract single page via chrome.extract skill
 */
async function extractSinglePage(url, selector) {
  const cmd = [
    VENV_PYTHON, AGENT_CLI, 'run', 'chrome.extract',
    '--arg', `url=${url}`,
    '--arg', 'mode=auto',
    '--arg', 'max_chars=10000'
  ];
  
  if (selector) {
    cmd.push('--arg', `selector=${selector}`);
  }
  
  const { stdout, stderr } = await execFileAsync(cmd[0], cmd.slice(1), {
    cwd: PROJECT_ROOT,
    timeout: 120000 // 2 minutes
  });
  
  return parseExtractionOutput(stdout, stderr, url);
}

/**
 * Crawl multiple pages
 */
async function crawlPages(urls, maxPages, schema) {
  const results = [];
  let crawled = 0;
  
  for (const url of urls) {
    if (crawled >= maxPages) break;
    
    try {
      const data = await extractSinglePage(url);
      results.push({ url, ...data, crawled_at: new Date().toISOString() });
      crawled++;
      
      // Extract links for further crawling (if schema allows)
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

/**
 * Deep research: search → extract → synthesize
 */
async function deepResearch(topic, depth, sourceCount) {
  // Step 1: Search via chrome.search skill
  const searchResults = await searchWeb(topic, sourceCount);
  
  // Step 2: Extract content from top results
  const urls = searchResults.slice(0, sourceCount).map(r => r.url);
  const extracted = await crawlPages(urls, sourceCount);
  
  // Step 3: Synthesize via LLM (using agent's research skill)
  const synthesis = await synthesizeResearch(topic, extracted, depth);
  
  return {
    topic,
    sources: extracted,
    synthesis,
    searched_at: new Date().toISOString()
  };
}

/**
 * Search web via chrome.search skill
 */
async function searchWeb(query, numResults) {
  const cmd = [
    VENV_PYTHON, AGENT_CLI, 'run', 'chrome.search',
    '--arg', `query=${query}`,
    '--arg', `num_results=${numResults}`
  ];
  
  const { stdout } = await execFileAsync(cmd[0], cmd.slice(1), {
    cwd: PROJECT_ROOT,
    timeout: 60000
  });
  
  return parseSearchOutput(stdout);
}

/**
 * Synthesize research via chrome.research skill
 */
async function synthesizeResearch(topic, sources, depth) {
  const cmd = [
    VENV_PYTHON, AGENT_CLI, 'run', 'chrome.research',
    '--arg', `topic=${topic}`,
    '--arg', `depth=${depth}`,
    '--arg', `sources=${sources.length}`
  ];
  
  const { stdout } = await execFileAsync(cmd[0], cmd.slice(1), {
    cwd: PROJECT_ROOT,
    timeout: 180000
  });
  
  return parseResearchOutput(stdout);
}

/**
 * Ensure Chrome CDP is ready
 */
async function ensureChromeCDPReady() {
  // Check CDP endpoint
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  try {
    await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 5000 });
  } catch (err) {
    // Launch Chrome via ADB
    await launchChrome();
    // Wait for CDP
    await new Promise(r => setTimeout(r, 3000));
    await execAsync('curl', ['-s', '-f', 'http://localhost:9222/json/version'], { timeout: 10000 });
  }
}

/**
 * Launch Chrome on device
 */
async function launchChrome() {
  const { execFile } = require('child_process');
  const { promisify } = require('util');
  const execAsync = promisify(execFile);
  
  await execAsync('adb', ['shell', 'monkey', '-p', 'com.android.chrome', '-c', 'android.intent.category.LAUNCHER', '1'], {
    timeout: 10000
  });
  
  // Setup CDP forward
  await execAsync('adb', ['forward', 'tcp:9222', 'localabstract:chrome_devtools_remote'], {
    timeout: 5000
  });
}

/**
 * Collect basic artifacts (screenshot, JSON, HTML)
 */
async function collectBasicArtifacts(url) {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) {
    files = await fs.readdir(runPath).catch(() => []);
  }
  
  return {
    screenshot: files.find(f => f.endsWith('.png')) ? path.join(runPath, files.find(f => f.endsWith('.png'))) : null,
    json_output: files.find(f => f.endsWith('.json')) ? path.join(runPath, files.find(f => f.endsWith('.json'))) : null,
    html_output: files.find(f => f.endsWith('.html')) ? path.join(runPath, files.find(f => f.endsWith('.html'))) : null,
    source_url: url
  };
}

/**
 * Collect standard artifacts (CSV, PDF, sitemap)
 */
async function collectStandardArtifacts(data) {
  const basic = await collectBasicArtifacts(data[0]?.url);
  
  // Generate CSV
  const csvPath = await generateCSV(data);
  
  // Generate PDF report
  const pdfPath = await generatePDFReport(data);
  
  // Generate sitemap
  const sitemapPath = await generateSitemap(data);
  
  return {
    ...basic,
    csv: csvPath,
    pdf: pdfPath,
    sitemap: sitemapPath
  };
}

/**
 * Generate research report (Markdown + Notion-ready)
 */
async function generateResearchReport(researchData, topic) {
  const { sources, synthesis } = researchData;
  
  const reportDir = path.join(PROJECT_ROOT, 'runs', `research_${Date.now()}`);
  await fs.mkdir(reportDir, { recursive: true });
  
  // Markdown report
  const md = generateMarkdownReport(topic, sources, synthesis);
  const mdPath = path.join(reportDir, 'report.md');
  await fs.writeFile(mdPath, md);
  
  // JSON for programmatic access
  const jsonPath = path.join(reportDir, 'report.json');
  await fs.writeFile(jsonPath, JSON.stringify(researchData, null, 2));
  
  // Executive summary
  const summary = generateExecutiveSummary(synthesis);
  const summaryPath = path.join(reportDir, 'EXECUTIVE_SUMMARY.md');
  await fs.writeFile(summaryPath, summary);
  
  return {
    markdown_report: mdPath,
    json_report: jsonPath,
    executive_summary: summaryPath,
    notion_ready: true
  };
}

/**
 * Generate CSV from extracted data
 */
async function generateCSV(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `csv_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  
  const csvPath = path.join(runDir, 'data.csv');
  const headers = ['url', 'title', 'text_length', 'links_count', 'tables_count', 'extracted_at'];
  const rows = data.map(d => [
    d.url,
    (d.title || '').replace(/"/g, '""'),
    d.text?.length || 0,
    d.links?.length || 0,
    d.tables?.length || 0,
    d.crawled_at || new Date().toISOString()
  ]);
  
  const csv = [headers.join(','), ...rows.map(r => r.map(v => `"${v}"`).join(','))].join('\n');
  await fs.writeFile(csvPath, csv);
  
  return csvPath;
}

/**
 * Generate PDF report (via chrome.pdf skill)
 */
async function generatePDFReport(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `pdf_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  const pdfPath = path.join(runDir, 'report.pdf');
  
  // Use first URL for PDF
  const url = data[0]?.url;
  if (url) {
    const cmd = [
      VENV_PYTHON, AGENT_CLI, 'run', 'chrome.pdf',
      '--arg', `url=${url}`,
      '--arg', `path=${pdfPath}`
    ];
    
    await execFileAsync(cmd[0], cmd.slice(1), {
      cwd: PROJECT_ROOT,
      timeout: 60000
    });
  }
  
  return pdfPath;
}

/**
 * Generate sitemap.xml
 */
async function generateSitemap(data) {
  const runDir = path.join(PROJECT_ROOT, 'runs', `sitemap_${Date.now()}`);
  await fs.mkdir(runDir, { recursive: true });
  const sitemapPath = path.join(runDir, 'sitemap.xml');
  
  const urls = data.map(d => ({
    url: d.url,
    lastmod: d.crawled_at || new Date().toISOString().split('T')[0],
    changefreq: 'weekly',
    priority: 0.8
  }));
  
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.map(u => `  <url>
    <loc>${u.url}</loc>
    <lastmod>${u.lastmod}</lastmod>
    <changefreq>${u.changefreq}</changefreq>
    <priority>${u.priority}</priority>
  </url>`).join('\n')}
</urlset>`;
  
  await fs.writeFile(sitemapPath, xml);
  return sitemapPath;
}

/**
 * Generate Markdown report
 */
function generateMarkdownReport(topic, sources, synthesis) {
  return `# Research Report: ${topic}

**Generated:** ${new Date().toISOString()}
**Sources Analyzed:** ${sources.length}
**Research Depth:** Comprehensive

---

## Executive Summary
${synthesis?.summary || 'Summary not available'}

---

## Key Findings
${synthesis?.findings?.map((f, i) => `${i+1}. ${f}`).join('\n') || 'No findings extracted'}

---

## Sources Analyzed
| # | URL | Title | Extracted | Status |
|---|-----|-------|-----------|--------|
${sources.map((s, i) => `| ${i+1} | ${s.url} | ${s.title || 'N/A'} | ${s.text?.length || 0} chars | ${s.error ? '❌ Error' : '✅ Success'}`).join('\n')}

---

## Detailed Findings
${synthesis?.details || 'No detailed analysis available'}

---

## Confidence Score
${synthesis?.confidence || 'N/A'}/100

---

## Recommendations
${synthesis?.recommendations?.map(r => `- ${r}`).join('\n') || 'No recommendations'}

---

*Generated by OpenCode Android Automation via Chrome CDP*
`;
}

/**
 * Generate executive summary
 */
function generateExecutiveSummary(synthesis) {
  return `# Executive Summary: ${synthesis?.topic || 'Research Topic'}

## TL;DR
${synthesis?.summary || 'No summary available'}

## Top 3 Insights
${synthesis?.findings?.slice(0,3).map((f, i) => `${i+1}. ${f}`).join('\n') || 'No insights'}

## Action Items
${synthesis?.recommendations?.slice(0,3).map(r => `- [ ] ${r}`).join('\n') || 'No actions'}

## Confidence: ${synthesis?.confidence || 'N/A'}/100
`;
}

/**
 * Generate summaries
 */
function generateBasicSummary(data) {
  return {
    pages_extracted: 1,
    total_chars: data.text?.length || 0,
    links_found: data.links?.length || 0,
    tables_found: data.tables?.length || 0,
    success: !data.error
  };
}

function generateStandardSummary(data) {
  const successful = data.filter(d => !d.error);
  return {
    pages_crawled: data.length,
    successful,
    failed: data.length - successful.length,
    total_chars: successful.reduce((s, d) => s + (d.text?.length || 0), 0),
    total_links: successful.reduce((s, d) => s + (d.links?.length || 0), 0),
    unique_domains: [...new Set(successful.map(d => new URL(d.url).hostname))].length
  };
}

function generatePremiumSummary(data) {
  return {
    topic: data.topic,
    sources_analyzed: data.sources?.length || 0,
    synthesis_length: data.synthesis?.summary?.length || 0,
    confidence: data.synthesis?.confidence || 0,
    report_generated: true
  };
}

/**
 * Parse outputs
 */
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

module.exports = { handleChromeCDP };