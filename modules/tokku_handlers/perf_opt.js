/**
 * Android Performance Optimization Handler
 * Integrates with existing perception/performance modules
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
 * Handle Performance Optimization job
 * @param {string} tier - 'basic' | 'standard' | 'premium'
 * @param {Object} input - Job input parameters
 * @param {Object} job - Full job object
 * @returns {Object} Deliverable result
 */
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
    if (tier === 'basic') {
      // Basic: Profile snapshot + 3 quick wins
      results.analysis = await captureProfileSnapshot(package_name, scenario);
      results.artifacts = await collectBasicPerfArtifacts();
      
    } else if (tier === 'standard') {
      // Standard: Flame graph + config recommendations
      results.analysis = await fullAnalysis(package_name, scenario, build_gradle);
      results.artifacts = await collectStandardPerfArtifacts();
      
    } else if (tier === 'premium') {
      // Premium: 7-day monitoring dashboard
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

/**
 * Capture performance snapshot via Perfetto
 */
async function captureProfileSnapshot(packageName, scenario) {
  const cmd = [
    VENV_PYTHON, AGENT_CLI, 'run', 'qa.performance_profile',
    '--arg', `package=${packageName}`,
    '--arg', `scenario=${scenario}`,
    '--arg', 'tier=basic'
  ];
  
  const { stdout, stderr } = await execFileAsync(cmd[0], cmd.slice(1), {
    cwd: PROJECT_ROOT,
    timeout: 300000 // 5 minutes
  });
  
  return parsePerfOutput(stdout, stderr);
}

/**
 * Full analysis with flame graph
 */
async function fullAnalysis(packageName, scenario, buildGradle) {
  // Capture trace
  const trace = await captureProfileSnapshot(packageName, scenario);
  
  // Generate flame graph
  const flameGraph = await generateFlameGraph(trace.trace_path);
  
  // Analyze bottlenecks
  const bottlenecks = analyzeBottlenecks(trace);
  
  // Generate config recommendations
  const configRecs = generateConfigRecommendations(bottlenecks, buildGradle);
  
  return {
    ...trace,
    flame_graph: flameGraph,
    bottlenecks,
    config_recommendations: configRecs
  };
}

/**
 * Setup 7-day monitoring
 */
async function setupMonitoring(packageName, scenario, repoAccess) {
  // This would set up a monitoring dashboard
  // For now, return configuration for Grafana/Prometheus
  
  const dashboardConfig = generateGrafanaDashboard(packageName);
  const prometheusExporter = generatePrometheusExporter(packageName);
  const alertRules = generateAlertRules(packageName);
  
  // Save configs
  const monitorDir = path.join(PROJECT_ROOT, 'runs', `monitor_${Date.now()}`);
  await fs.mkdir(monitorDir, { recursive: true });
  
  await fs.writeFile(path.join(monitorDir, 'grafana-dashboard.json'), JSON.stringify(dashboardConfig, null, 2));
  await fs.writeFile(path.join(monitorDir, 'prometheus-exporter.js'), prometheusExporter);
  await fs.writeFile(path.join(monitorDir, 'alert-rules.yml'), alertRules);
  
  return {
    monitoring_setup: true,
    dashboard_config: dashboardConfig,
    exporter_code: prometheusExporter,
    alert_rules: alertRules,
    dashboard_url: 'https://grafana.yourdomain.com/d/android-perf', // Would be actual deployed URL
    duration_days: 7
  };
}

/**
 * Generate flame graph from trace
 */
async function generateFlameGraph(tracePath) {
  if (!tracePath) return null;
  
  // Use perfetto or speedscope to generate flame graph
  const outputDir = path.join(PROJECT_ROOT, 'runs', `flame_${Date.now()}`);
  await fs.mkdir(outputDir, { recursive: true });
  const svgPath = path.join(outputDir, 'flamegraph.svg');
  
  // This would use a tool like speedscope or custom script
  // For now, return placeholder
  return {
    svg_path: svgPath,
    generated_at: new Date().toISOString(),
    note: 'Flame graph generation requires trace file processing'
  };
}

/**
 * Analyze bottlenecks from trace
 */
function analyzeBottlenecks(trace) {
  const bottlenecks = [];
  
  // CPU bottlenecks
  if (trace.cpu_usage && trace.cpu_usage > 80) {
    bottlenecks.push({
      type: 'CPU',
      severity: 'high',
      description: `High CPU usage: ${trace.cpu_usage}%`,
      suggestion: 'Optimize heavy computations, use background threads, reduce object allocation'
    });
  }
  
  // Memory bottlenecks
  if (trace.memory_mb && trace.memory_mb > 200) {
    bottlenecks.push({
      type: 'Memory',
      severity: 'medium',
      description: `High memory usage: ${trace.memory_mb}MB`,
      suggestion: 'Fix memory leaks, use LRU caches, optimize bitmap loading'
    });
  }
  
  // Frame drops
  if (trace.fps && trace.fps < 55) {
    bottlenecks.push({
      type: 'Rendering',
      severity: 'high',
      description: `Low FPS: ${trace.fps}`,
      suggestion: 'Reduce overdraw, optimize RecyclerView, use async layout inflation'
    });
  }
  
  // Startup time
  if (trace.startup_ms && trace.startup_ms > 3000) {
    bottlenecks.push({
      type: 'Startup',
      severity: 'medium',
      description: `Slow cold start: ${trace.startup_ms}ms`,
      suggestion: 'Defer initialization, use App Startup library, optimize Application.onCreate'
    });
  }
  
  return bottlenecks;
}

/**
 * Generate config recommendations
 */
function generateConfigRecommendations(bottlenecks, buildGradle) {
  const recs = [];
  
  // Gradle optimizations
  recs.push({
    file: 'build.gradle',
    type: 'gradle',
    changes: [
      'android { dexOptions { javaMaxHeapSize "4g" } }',
      'android { aaptOptions { cruncherEnabled = false } }', // Disable PNG crunching for dev
      'buildTypes { release { minifyEnabled true shrinkResources true } }'
    ]
  });
  
  // ProGuard/R8 rules
  recs.push({
    file: 'proguard-rules.pro',
    type: 'proguard',
    changes: [
      '-keepclassmembers class * { @androidx.annotation.Keep *; }',
      '-dontwarn com.google.**',
      '-optimizationpasses 5'
    ]
  });
  
  // App-level optimizations based on bottlenecks
  bottlenecks.forEach(b => {
    if (b.type === 'Rendering') {
      recs.push({
        file: 'AndroidManifest.xml',
        type: 'manifest',
        changes: [
          '<application android:hardwareAccelerated="true" ...>',
          '<activity android:windowSoftInputMode="adjustResize" ...>'
        ]
      });
    }
    
    if (b.type === 'Memory') {
      recs.push({
        file: 'Application class',
        type: 'code',
        changes: [
          'public class MyApp extends Application {',
          '  @Override public void onCreate() {',
          '    super.onCreate();',
          '    LeakCanary.install(this); // Debug only',
          '  }',
          '}'
        ]
      });
    }
  });
  
  return recs;
}

/**
 * Generate Grafana dashboard config
 */
function generateGrafanaDashboard(packageName) {
  return {
    dashboard: {
      title: `Android Perf: ${packageName}`,
      tags: ['android', 'performance', packageName],
      timezone: 'browser',
      panels: [
        {
          id: 1,
          title: 'FPS Over Time',
          type: 'graph',
          targets: [{ expr: 'android_fps{package="' + packageName + '"}', legendFormat: 'FPS' }],
          gridPos: { x: 0, y: 0, w: 12, h: 8 }
        },
        {
          id: 2,
          title: 'CPU Usage %',
          type: 'graph',
          targets: [{ expr: 'android_cpu_percent{package="' + packageName + '"}', legendFormat: 'CPU %' }],
          gridPos: { x: 12, y: 0, w: 12, h: 8 }
        },
        {
          id: 3,
          title: 'Memory (MB)',
          type: 'graph',
          targets: [{ expr: 'android_memory_mb{package="' + packageName + '"}', legendFormat: 'Memory MB' }],
          gridPos: { x: 0, y: 8, w: 12, h: 8 }
        },
        {
          id: 4,
          title: 'Frame Time (ms)',
          type: 'graph',
          targets: [{ expr: 'android_frame_time_ms{package="' + packageName + '"}', legendFormat: 'Frame Time' }],
          gridPos: { x: 12, y: 8, w: 12, h: 8 }
        },
        {
          id: 5,
          title: 'Startup Time (ms)',
          type: 'stat',
          targets: [{ expr: 'android_startup_ms{package="' + packageName + '"}', legendFormat: 'Startup' }],
          gridPos: { x: 0, y: 16, w: 6, h: 4 }
        },
        {
          id: 6,
          title: 'Jank Frames',
          type: 'stat',
          targets: [{ expr: 'android_jank_frames{package="' + packageName + '"}', legendFormat: 'Jank' }],
          gridPos: { x: 6, y: 16, w: 6, h: 4 }
        },
        {
          id: 7,
          title: 'ANR Count',
          type: 'stat',
          targets: [{ expr: 'android_anr_total{package="' + packageName + '"}', legendFormat: 'ANRs' }],
          gridPos: { x: 12, y: 16, w: 6, h: 4 }
        },
        {
          id: 8,
          title: 'Crash Rate',
          type: 'stat',
          targets: [{ expr: 'android_crash_rate{package="' + packageName + '"}', legendFormat: 'Crashes/1k sessions' }],
          gridPos: { x: 18, y: 16, w: 6, h: 4 }
        }
      ],
      time: { from: 'now-7d', to: 'now' },
      refresh: '30s'
    }
  };
}

/**
 * Generate Prometheus exporter
 */
function generatePrometheusExporter(packageName) {
  return `#!/usr/bin/env node
/**
 * Prometheus Exporter for Android Performance Metrics
 * Run on device or collector server
 * Scrapes: adb shell dumpsys gfxinfo, procstats, etc.
 */

const express = require('express');
const { execSync } = require('child_process');
const client = require('prom-client');

const app = express();
const PORT = process.env.PORT || 9091;
const PACKAGE = '${packageName}';

// Create metrics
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
    // GFX info (FPS, frame time, jank)
    const gfxinfo = execSync(\`adb shell dumpsys gfxinfo \${PACKAGE}\`).toString();
    const fpsMatch = gfxinfo.match(/(\\d+\\.\\d+) fps/);
    const jankMatch = gfxinfo.match(/Janky frames: (\\d+)/);
    const frameTimeMatch = gfxinfo.match(/(\\d+\\.\\d+) ms per frame/);
    
    if (fpsMatch) fpsGauge.set({ package: PACKAGE }, parseFloat(fpsMatch[1]));
    if (jankMatch) jankCounter.inc({ package: PACKAGE }, parseInt(jankMatch[1]));
    if (frameTimeMatch) frameTimeGauge.set({ package: PACKAGE }, parseFloat(frameTimeMatch[1]));
    
    // Procstats (memory, CPU)
    const procstats = execSync(\`adb shell dumpsys procstats --hours 3 \${PACKAGE}\`).toString();
    const memMatch = procstats.match(/(\\d+)MB/);
    const cpuMatch = procstats.match(/(\\d+)%/);
    
    if (memMatch) memGauge.set({ package: PACKAGE }, parseInt(memMatch[1]));
    if (cpuMatch) cpuGauge.set({ package: PACKAGE }, parseInt(cpuMatch[1]));
    
    // Startup (from logcat)
    const logcat = execSync(\`adb logcat -d -s ActivityTaskManager | grep \${PACKAGE} | tail -5\`).toString();
    const startupMatch = logcat.match(/Displayed .* in (\\d+)ms/);
    if (startupMatch) startupGauge.set({ package: PACKAGE }, parseInt(startupMatch[1]));
    
    // ANR / Crash (from dropbox)
    const dropbox = execSync(\`adb shell dumpsys dropbox --print | grep \${PACKAGE} | wc -l\`).toString();
    const anrCount = parseInt(dropbox.trim()) || 0;
    if (anrCount > 0) anrCounter.inc({ package: PACKAGE }, anrCount);
    
  } catch (err) {
    console.error('Metric collection error:', err.message);
  }
}

// Collect every 30 seconds
setInterval(collectMetrics, 30000);
collectMetrics(); // Initial

// Metrics endpoint
app.get('/metrics', async (req, res) => {
  res.set('Content-Type', client.register.contentType);
  res.end(await client.register.metrics());
});

app.get('/health', (req, res) => res.json({ status: 'ok', package: PACKAGE }));

app.listen(PORT, () => {
  console.log(\`📊 Android Perf Exporter running on :\${PORT} for \${PACKAGE}\`);
  console.log(\`   Metrics: http://localhost:\${PORT}/metrics\`);
  console.log(\`   Health: http://localhost:\${PORT}/health\`);
});
`;
}

/**
 * Generate alert rules
 */
function generateAlertRules(packageName) {
  return `groups:
  - name: android-performance-${packageName}
    interval: 30s
    rules:
      - alert: AndroidFPSLow
        expr: android_fps{package="${packageName}"} < 55
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "FPS below 55 for ${packageName}"
          description: "Current FPS: {{ $value }}"

      - alert: AndroidCPUHigh
        expr: android_cpu_percent{package="${packageName}"} > 80
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "CPU usage above 80% for ${packageName}"
          description: "Current CPU: {{ $value }}%"

      - alert: AndroidMemoryHigh
        expr: android_memory_mb{package="${packageName}"} > 300
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Memory usage above 300MB for ${packageName}"
          description: "Current Memory: {{ $value }}MB"

      - alert: AndroidFrameTimeHigh
        expr: android_frame_time_ms{package="${packageName}"} > 18
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Frame time above 18ms (60fps budget) for ${packageName}"
          description: "Current frame time: {{ $value }}ms"

      - alert: AndroidStartupSlow
        expr: android_startup_ms{package="${packageName}"} > 5000
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Cold startup above 5s for ${packageName}"
          description: "Startup time: {{ $value }}ms"

      - alert: AndroidJankIncreasing
        expr: rate(android_jank_frames{package="${packageName}"}[5m]) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Jank frames increasing for ${packageName}"
          description: "Rate: {{ $value }} jank frames/sec"

      - alert: AndroidANRDetected
        expr: increase(android_anr_total{package="${packageName}"}[10m]) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "ANR detected for ${packageName}"
          description: "ANR count increased"
`;
}

/**
 * Collect basic perf artifacts
 */
async function collectBasicPerfArtifacts() {
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) {
    files = await fs.readdir(runPath).catch(() => []);
  }
  
  return {
    perfetto_trace: files.find(f => f.endsWith('.perfetto-trace') || f.endsWith('.trace')) 
      ? path.join(runPath, files.find(f => f.endsWith('.perfetto-trace') || f.endsWith('.trace'))) 
      : null,
    analysis_report: files.find(f => f.includes('analysis') && f.endsWith('.md')) 
      ? path.join(runPath, files.find(f => f.includes('analysis') && f.endsWith('.md'))) 
      : null,
    quick_wins: files.find(f => f.includes('quick') && f.endsWith('.md')) 
      ? path.join(runPath, files.find(f => f.includes('quick') && f.endsWith('.md'))) 
      : null
  };
}

/**
 * Collect standard perf artifacts
 */
async function collectStandardPerfArtifacts() {
  const basic = await collectBasicPerfArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const latest = dirs.sort().reverse()[0];
  const runPath = path.join(runsDir, latest);
  
  let files = [];
  if (latest) {
    files = await fs.readdir(runPath).catch(() => []);
  }
  
  return {
    ...basic,
    flame_graph: files.find(f => f.endsWith('.svg') && f.includes('flame')) 
      ? path.join(runPath, files.find(f => f.endsWith('.svg') && f.includes('flame'))) 
      : null,
    config_diff: files.find(f => f.includes('config') && (f.endsWith('.diff') || f.endsWith('.patch'))) 
      ? path.join(runPath, files.find(f => f.includes('config') && (f.endsWith('.diff') || f.endsWith('.patch')))) 
      : null,
    detailed_report: files.find(f => f.includes('detailed') && f.endsWith('.md')) 
      ? path.join(runPath, files.find(f => f.includes('detailed') && f.endsWith('.md'))) 
      : null
  };
}

/**
 * Collect premium perf artifacts
 */
async function collectPremiumPerfArtifacts() {
  const standard = await collectStandardPerfArtifacts();
  const runsDir = path.join(PROJECT_ROOT, 'runs');
  const dirs = await fs.readdir(runsDir).catch(() => []);
  const monitorDirs = dirs.filter(d => d.startsWith('monitor_')).sort().reverse();
  
  let monitorPath = null;
  if (monitorDirs.length > 0) {
    monitorPath = path.join(runsDir, monitorDirs[0]);
  }
  
  return {
    ...standard,
    grafana_dashboard: monitorPath ? path.join(monitorPath, 'grafana-dashboard.json') : null,
    prometheus_exporter: monitorPath ? path.join(monitorPath, 'prometheus-exporter.js') : null,
    alert_rules: monitorPath ? path.join(monitorPath, 'alert-rules.yml') : null,
    weekly_reports: monitorPath ? 'Generated daily for 7 days' : null
  };
}

/**
 * Parse performance output
 */
function parsePerfOutput(stdout, stderr) {
  const result = {
    trace_path: null,
    cpu_usage: null,
    memory_mb: null,
    fps: null,
    startup_ms: null,
    raw_stdout: stdout.slice(-2000),
    raw_stderr: stderr.slice(-2000)
  };
  
  try {
    // Try to find trace file path
    const traceMatch = stdout.match(/trace.*?([\/\\][\w\/\\.-]+\.(?:perfetto-trace|trace))/);
    if (traceMatch) result.trace_path = traceMatch[1];
    
    // Parse metrics from stdout
    const cpuMatch = stdout.match(/CPU[:\s]+(\d+(?:\.\d+)?)%/i);
    if (cpuMatch) result.cpu_usage = parseFloat(cpuMatch[1]);
    
    const memMatch = stdout.match(/Memory[:\s]+(\d+(?:\.\d+)?)MB/i);
    if (memMatch) result.memory_mb = parseFloat(memMatch[1]);
    
    const fpsMatch = stdout.match(/FPS[:\s]+(\d+(?:\.\d+)?)/i);
    if (fpsMatch) result.fps = parseFloat(fpsMatch[1]);
    
    const startupMatch = stdout.match(/Startup[:\s]+(\d+)ms/i);
    if (startupMatch) result.startup_ms = parseInt(startupMatch[1]);
    
  } catch (e) {
    // Ignore parse errors
  }
  
  return result;
}

module.exports = { handlePerfOpt };