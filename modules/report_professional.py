"""
Professional HTML Report Generator for Mobile QA Agent
Self-contained HTML with embedded base64 screenshots, executive summary, 
step timeline with method tracking, and logcat crash/ANR section.
"""
from __future__ import annotations

import base64
import html
import json
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


@dataclass
class ProfessionalStep:
    """Enhanced step with method tracking for professional report."""
    index: int
    step_id: str
    name: str
    status: str = "INFO"
    method: str = "unknown"  # cache, xml, semantic, vision, fallback, error
    duration_ms: int = 0
    detail: str = ""
    selector_used: str = ""
    evidence_paths: list[str] = field(default_factory=list)
    evidence_base64: list[str] = field(default_factory=list)
    timestamp: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ProfessionalReport:
    """
    Generates professional self-contained HTML report with:
    - Executive Summary (app info, device info, totals, pass/fail, crash/ANR)
    - Step Timeline with method badges (Cache/XML/AI), duration, screenshots
    - Logcat Crash/ANR section
    - Embedded base64 screenshots for portability
    """
    
    STATUS_COLORS = {
        "PASS": "#16a34a",
        "FAIL": "#dc2626",
        "INFO": "#2563eb",
        "SKIP": "#ca8a04",
        "ERROR": "#7c2d12",
    }
    
    METHOD_COLORS = {
        "cache": "#059669",      # emerald - zero token
        "xml": "#2563eb",        # blue - XML/UI tree
        "semantic": "#7c3aed",   # violet - semantic search
        "vision": "#ea580c",     # orange - vision/LLM
        "fallback": "#dc2626",   # red - fallback chain
        "error": "#7c2d12",      # dark red
        "unknown": "#64748b",    # slate
    }
    
    METHOD_LABELS = {
        "cache": "⚡ Cache",
        "xml": "📋 XML",
        "semantic": "🎯 Semantic",
        "vision": "👁️ Vision",
        "fallback": "🔄 Fallback",
        "error": "❌ Error",
        "unknown": "❓ Unknown",
    }

    def __init__(
        self,
        skill_name: str,
        args: dict,
        run_dir: str | Path,
        profile_data: dict | None = None,
        embed_screenshots: bool = True,
        max_screenshot_size_kb: int = 200,
    ):
        self.skill_name = skill_name
        self.args = args
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.profile_data = profile_data or {}
        self.embed_screenshots = embed_screenshots
        self.max_screenshot_size_kb = max_screenshot_size_kb
        
        self.started_at = time.time()
        self.started_iso = datetime.now().isoformat(timespec="seconds")
        self.steps: list[ProfessionalStep] = []
        self.meta: dict[str, Any] = {}
        self.crash_detected = False
        self.anr_detected = False
        self.logcat_snippet = ""
        self.device_info: dict = {}
        self.app_info: dict = {}

    def set_meta(self, **kwargs: Any) -> None:
        self.meta.update(kwargs)
        if "device" in kwargs:
            self.device_info = kwargs["device"]
        if "app" in kwargs:
            self.app_info = kwargs["app"]

    def set_crash_info(self, crash: bool, anr: bool, logcat: str = "") -> None:
        self.crash_detected = crash
        self.anr_detected = anr
        self.logcat_snippet = logcat[:5000] if logcat else ""

    def add_step(
        self,
        index: int,
        step_id: str,
        name: str,
        status: str = "INFO",
        method: str = "unknown",
        duration_ms: int = 0,
        detail: str = "",
        selector_used: str = "",
        evidence_paths: list[str] | None = None,
    ) -> None:
        """Add step with evidence, optionally embedding screenshots/videos as base64."""
        evidence_paths = evidence_paths or []
        evidence_base64 = []
        
        if self.embed_screenshots:
            for path in evidence_paths:
                try:
                    full_path = self.run_dir / path
                    if not full_path.exists():
                        continue
                        
                    suffix = full_path.suffix.lower()
                    size_kb = full_path.stat().st_size / 1024
                    
                    if suffix in (".png", ".jpg", ".jpeg", ".webp"):
                        # Image
                        if size_kb <= self.max_screenshot_size_kb:
                            with open(full_path, "rb") as f:
                                b64 = base64.b64encode(f.read()).decode("utf-8")
                                evidence_base64.append(f"data:image/png;base64,{b64}")
                        else:
                            evidence_base64.append(f"[Screenshot too large: {size_kb:.0f}KB > {self.max_screenshot_size_kb}KB limit]")
                            
                    elif suffix in (".mp4", ".webm", ".mov"):
                        # Video - embed if small enough, otherwise link to file
                        max_video_kb = self.max_screenshot_size_kb * 50  # 10MB default for video
                        if size_kb <= max_video_kb:
                            with open(full_path, "rb") as f:
                                b64 = base64.b64encode(f.read()).decode("utf-8")
                                mime = "video/mp4" if suffix == ".mp4" else f"video/{suffix[1:]}"
                                evidence_base64.append(f"data:{mime};base64,{b64}")
                        else:
                            # Too large - store path for linking
                            evidence_base64.append(f"[Video: {path} ({size_kb:.0f}KB) - too large to embed]")
                            # Store path for HTML linking
                            if not hasattr(self, '_video_links'):
                                self._video_links = {}
                            self._video_links[path] = str(full_path.relative_to(self.run_dir))
                            
                except Exception:
                    pass
        
        self.steps.append(ProfessionalStep(
            index=index,
            step_id=step_id,
            name=name,
            status=status.upper(),
            method=method.lower(),
            duration_ms=duration_ms,
            detail=detail,
            selector_used=selector_used,
            evidence_paths=evidence_paths,
            evidence_base64=evidence_base64,
            timestamp=datetime.now().isoformat(timespec="seconds"),
        ))

    def counts(self) -> dict[str, int]:
        counts = {"PASS": 0, "FAIL": 0, "INFO": 0, "SKIP": 0}
        for step in self.steps:
            counts[step.status] = counts.get(step.status, 0) + 1
        return counts

    def method_counts(self) -> dict[str, int]:
        counts = {}
        for step in self.steps:
            counts[step.method] = counts.get(step.method, 0) + 1
        return counts

    def finish(self) -> tuple[Path, Path]:
        """Generate JSON and professional HTML report."""
        elapsed = round(time.time() - self.started_at, 1)
        
        # JSON output
        payload = {
            "skill": self.skill_name,
            "args": self.args,
            "profile": self.profile_data.get("name", "") if self.profile_data else "",
            "package": self.profile_data.get("package", "") if self.profile_data else self.args.get("package", ""),
            "started_at": self.started_iso,
            "elapsed_seconds": elapsed,
            "counts": self.counts(),
            "method_counts": self.method_counts(),
            "meta": self.meta,
            "device": self.device_info,
            "app": self.app_info,
            "crash": self.crash_detected,
            "anr": self.anr_detected,
            "logcat_snippet": self.logcat_snippet,
            "steps": [s.as_dict() for s in self.steps],
        }
        
        json_path = self.run_dir / "result.json"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        
        # HTML output
        html_path = self.run_dir / "report.html"
        html_path.write_text(self._render_html(elapsed), encoding="utf-8")
        
        return json_path, html_path

    def _render_html(self, elapsed: float) -> str:
        counts = self.counts()
        method_counts = self.method_counts()
        
        # Executive summary chips
        status_chips = "".join(
            f'<span class="status-chip" style="background:{self.STATUS_COLORS.get(status, "#334155")}">'
            f'{status} {count}</span>'
            for status, count in counts.items()
            if count
        )
        
        method_chips = "".join(
            f'<span class="method-chip" style="background:{self.METHOD_COLORS.get(method, "#64748b")}">'
            f'{self.METHOD_LABELS.get(method, method)} {count}</span>'
            for method, count in method_counts.items()
            if count
        )
        
        # Crash/ANR status
        crash_status = "DETECTED" if self.crash_detected else "CLEAN"
        anr_status = "DETECTED" if self.anr_detected else "CLEAN"
        crash_color = self.STATUS_COLORS["FAIL"] if self.crash_detected else self.STATUS_COLORS["PASS"]
        anr_color = self.STATUS_COLORS["FAIL"] if self.anr_detected else self.STATUS_COLORS["PASS"]
        
        # Device info
        device_json = html.escape(json.dumps(self.device_info, ensure_ascii=False, indent=2))
        app_json = html.escape(json.dumps(self.app_info, ensure_ascii=False, indent=2))
        meta_json = html.escape(json.dumps(self.meta, ensure_ascii=False, indent=2))
        
        # Steps
        step_cards = []
        for step in self.steps:
            color = self.STATUS_COLORS.get(step.status, "#334155")
            method_color = self.METHOD_COLORS.get(step.method, "#64748b")
            method_label = self.METHOD_LABELS.get(step.method, step.method)
            
            # Evidence (screenshots & videos)
            evidence_html = []
            for i, (path, b64) in enumerate(zip(step.evidence_paths, step.evidence_base64)):
                safe_name = html.escape(path)
                if b64.startswith("data:image"):
                    evidence_html.append(
                        f'<figure class="evidence-fig">'
                        f'<img src="{b64}" alt="{safe_name}" loading="lazy">'
                        f'<figcaption>{safe_name}</figcaption>'
                        f'</figure>'
                    )
                elif b64.startswith("data:video"):
                    evidence_html.append(
                        f'<figure class="evidence-fig">'
                        f'<video controls src="{b64}" style="max-width:100%; max-height:400px;"></video>'
                        f'<figcaption>{safe_name} (video)</figcaption>'
                        f'</figure>'
                    )
                elif b64.startswith("[Video:") and hasattr(self, '_video_links'):
                    # Large video - link to file
                    for vid_path, vid_rel in self._video_links.items():
                        if vid_path in path or path in vid_path:
                            evidence_html.append(
                                f'<figure class="evidence-fig">'
                                f'<video controls style="max-width:100%; max-height:400px;">'
                                f'<source src="{vid_rel}" type="video/mp4">'
                                f'Browser tidak mendukung video.'
                                f'</video>'
                                f'<figcaption>{safe_name} (video - 24MB)</figcaption>'
                                f'</figure>'
                            )
                            break
                elif b64.startswith("["):
                    evidence_html.append(f'<p class="evidence-note">{html.escape(b64)}</p>')
                else:
                    evidence_html.append(
                        f'<figure class="evidence-fig">'
                        f'<img src="{safe_name}" alt="{safe_name}" loading="lazy">'
                        f'<figcaption>{safe_name}</figcaption>'
                        f'</figure>'
                    )
            evidence_section = "".join(evidence_html)
            
            # Selector used
            selector_html = ""
            if step.selector_used:
                selector_html = f'<div class="selector-used"><strong>Selector:</strong> <code>{html.escape(step.selector_used)}</code></div>'
            
            duration_sec = step.duration_ms / 1000
            step_cards.append(f"""
            <article class="step-card" data-status="{step.status}" data-method="{step.method}">
              <div class="step-header">
                <span class="step-index">#{step.index}</span>
                <span class="status-badge" style="background:{color}">{html.escape(step.status)}</span>
                <span class="method-badge" style="background:{method_color}">{method_label}</span>
                <h3 class="step-name">{html.escape(step.name)}</h3>
                <span class="step-duration">{duration_sec:.2f}s</span>
              </div>
              {f'<p class="step-detail">{html.escape(step.detail)}</p>' if step.detail else ''}
              {selector_html}
              {f'<div class="step-evidence">{evidence_section}</div>' if evidence_section else ''}
            </article>
            """)
        
        # Logcat section
        logcat_html = ""
        if self.logcat_snippet:
            logcat_html = f"""
            <section class="logcat-section">
              <h2>📋 Logcat Crash/ANR Analysis</h2>
              <div class="crash-status">
                <span class="crash-badge" style="background:{crash_color}">Crash: {crash_status}</span>
                <span class="anr-badge" style="background:{anr_color}">ANR: {anr_status}</span>
              </div>
              <details class="logcat-detail">
                <summary>View logcat snippet ({len(self.logcat_snippet)} chars)</summary>
                <pre class="logcat-pre">{html.escape(self.logcat_snippet)}</pre>
              </details>
            </section>
            """
        else:
            logcat_html = f"""
            <section class="logcat-section">
              <h2>📋 Logcat Crash/ANR Analysis</h2>
              <div class="crash-status">
                <span class="crash-badge" style="background:{crash_color}">Crash: {crash_status}</span>
                <span class="anr-badge" style="background:{anr_color}">ANR: {anr_status}</span>
              </div>
              <p class="logcat-clean">✅ No crash/ANR detected in logcat.</p>
            </section>
            """
        
        # Profile info
        profile_name = self.profile_data.get("name", "N/A") if self.profile_data else "N/A"
        profile_package = self.profile_data.get("package", self.args.get("package", "N/A")) if self.profile_data else self.args.get("package", "N/A")
        profile_desc = self.profile_data.get("description", "") if self.profile_data else ""
        
        return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(self.skill_name)} — Mobile QA Agent Professional Report</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: #0b1120; color: #e2e8f0;
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    line-height: 1.6;
  }}
  header {{
    padding: 32px 32px 24px; 
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    border-bottom: 1px solid #334155;
  }}
  .header-content {{
    max-width: 1200px; margin: 0 auto;
  }}
  h1 {{ margin: 0 0 8px; font-size: 28px; font-weight: 700; }}
  .subtitle {{ color: #94a3b8; font-size: 14px; margin-bottom: 16px; }}
  .meta-row {{ display: flex; gap: 24px; flex-wrap: wrap; font-size: 13px; color: #cbd5e1; }}
  .meta-item {{ display: flex; align-items: center; gap: 6px; }}
  .meta-label {{ color: #64748b; }}
  .meta-value {{ font-weight: 500; }}
  
  .chips-container {{ margin-top: 20px; display: flex; gap: 8px; flex-wrap: wrap; }}
  .status-chip, .method-chip {{
    color: white; padding: 6px 12px; border-radius: 999px; 
    font-size: 12px; font-weight: 600; display: inline-flex; align-items: center; gap: 4px;
  }}
  
  main {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px 60px; }}
  
  /* Summary Cards */
  .summary-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 16px; margin-bottom: 32px;
  }}
  .summary-card {{
    background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
    padding: 20px 24px;
  }}
  .summary-card h3 {{ margin: 0 0 12px; font-size: 14px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px; }}
  .summary-card .value {{ font-size: 28px; font-weight: 700; color: #e2e8f0; }}
  .summary-card .label {{ font-size: 12px; color: #64748b; margin-top: 4px; }}
  
  /* Step Cards */
  .steps-section {{ margin-bottom: 32px; }}
  .section-title {{ 
    display: flex; align-items: center; gap: 12px; 
    margin-bottom: 16px; padding-bottom: 8px; border-bottom: 1px solid #1e293b;
  }}
  .section-title h2 {{ margin: 0; font-size: 20px; }}
  
  .step-card {{
    background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
    padding: 20px 24px; margin: 16px 0; transition: border-color 0.2s;
  }}
  .step-card:hover {{ border-color: #334155; }}
  .step-header {{
    display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px;
  }}
  .step-index {{ color: #64748b; font-size: 13px; font-weight: 600; }}
  .status-badge, .method-badge {{
    color: white; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px;
  }}
  .step-name {{ margin: 0; font-size: 16px; flex: 1; min-width: 200px; }}
  .step-duration {{ color: #64748b; font-size: 12px; font-variant-numeric: tabular-nums; }}
  .step-detail {{ color: #cbd5e1; margin: 8px 0 0; white-space: pre-wrap; font-size: 13px; }}
  .selector-used {{ 
    margin-top: 10px; padding: 8px 12px; background: #1e293b; 
    border-radius: 6px; font-size: 12px; color: #cbd5e1;
    border: 1px solid #334155;
  }}
  .selector-used code {{ color: #fbbf24; }}
  .step-evidence {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 16px; }}
  .evidence-fig {{ margin: 0; max-width: 320px; flex: 1 1 280px; }}
  .evidence-fig img {{ width: 100%; border-radius: 8px; border: 1px solid #334155; cursor: zoom-in; }}
  .evidence-fig figcaption {{ color: #64748b; font-size: 11px; margin-top: 6px; text-align: center; }}
  .evidence-note {{ color: #fbbf24; font-size: 12px; font-style: italic; }}
  
  /* Logcat Section */
  .logcat-section {{
    background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
    padding: 24px; margin-top: 24px;
  }}
  .logcat-section h2 {{ margin: 0 0 16px; font-size: 18px; display: flex; align-items: center; gap: 8px; }}
  .crash-status {{ display: flex; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }}
  .crash-badge, .anr-badge {{
    color: white; padding: 6px 12px; border-radius: 6px; font-size: 12px; font-weight: 600;
  }}
  .logcat-detail {{ border: 1px solid #334155; border-radius: 8px; overflow: hidden; }}
  .logcat-detail summary {{ 
    padding: 12px 16px; background: #1e293b; cursor: pointer; 
    font-weight: 600; color: #cbd5e1;
  }}
  .logcat-pre {{ 
    margin: 0; padding: 16px; background: #0b1120; color: #94a3b8;
    font-size: 11px; line-height: 1.5; max-height: 400px; overflow: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .logcat-clean {{ color: #16a34a; font-weight: 500; }}
  
  /* Meta sections */
  .meta-section {{
    background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
    padding: 16px; margin-top: 24px;
  }}
  .meta-section summary {{ cursor: pointer; color: #94a3b8; font-weight: 600; }}
  .meta-section pre {{ 
    margin: 12px 0 0; padding: 12px; background: #0b1120; 
    border-radius: 8px; font-size: 11px; color: #cbd5e1; overflow: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  
  /* Profile info badge */
  .profile-badge {{
    display: inline-flex; align-items: center; gap: 8px;
    background: #1e293b; border: 1px solid #334155; border-radius: 8px;
    padding: 8px 16px; font-size: 13px; margin-bottom: 16px;
  }}
  .profile-badge .label {{ color: #64748b; }}
  .profile-badge .value {{ color: #fbbf24; font-weight: 600; }}
  
  /* Responsive */
  @media (max-width: 768px) {{
    header, main {{ padding-left: 16px; padding-right: 16px; }}
    .step-header {{ flex-direction: column; align-items: flex-start; }}
    .step-name {{ width: 100%; }}
  }}
</style>
</head>
<body>
<header>
  <div class="header-content">
    <h1>{html.escape(self.skill_name)}</h1>
    <div class="subtitle">Mobile QA Agent Professional Report · {html.escape(self.started_iso)} · {elapsed}s</div>
    
    <div class="profile-badge">
      <span class="label">Profile:</span>
      <span class="value">{html.escape(profile_name)}</span>
      <span class="label">| Package:</span>
      <span class="value">{html.escape(profile_package)}</span>
    </div>
    {f'<p style="color:#94a3b8; font-size:13px; margin-top:8px;">{html.escape(profile_desc)}</p>' if profile_desc else ''}
    
    <div class="meta-row">
      <div class="meta-item"><span class="meta-label">Device:</span><span class="meta-value">{html.escape(self.device_info.get('model', 'Unknown'))}</span></div>
      <div class="meta-item"><span class="meta-label">Android:</span><span class="meta-value">{html.escape(self.device_info.get('android', 'Unknown'))}</span></div>
      <div class="meta-item"><span class="meta-label">Serial:</span><span class="meta-value">{html.escape(self.device_info.get('serial', 'Unknown'))}</span></div>
      <div class="meta-item"><span class="meta-label">Battery:</span><span class="meta-value">{html.escape(str(self.device_info.get('battery', 'Unknown')))}%</span></div>
    </div>
    
    <div class="chips-container">
      {status_chips}
    </div>
    <div class="chips-container" style="margin-top:8px;">
      {method_chips}
    </div>
  </div>
</header>

<main>
  <!-- Executive Summary -->
  <section class="summary-grid">
    <div class="summary-card">
      <h3>Total Steps</h3>
      <div class="value">{len(self.steps)}</div>
      <div class="label">{counts.get('PASS', 0)} passed · {counts.get('FAIL', 0)} failed</div>
    </div>
    <div class="summary-card">
      <h3>Duration</h3>
      <div class="value">{elapsed}s</div>
      <div class="label">Avg {elapsed/max(1,len(self.steps)):.1f}s per step</div>
    </div>
    <div class="summary-card">
      <h3>Success Rate</h3>
      <div class="value" style="color:{self.STATUS_COLORS['PASS'] if counts.get('FAIL',0)==0 else self.STATUS_COLORS['FAIL']}">
        {round(100*counts.get('PASS',0)/max(1,len(self.steps)),1)}%
      </div>
      <div class="label">Verdict: {'PASS' if counts.get('FAIL',0)==0 and not self.crash_detected and not self.anr_detected else 'FAIL'}</div>
    </div>
    <div class="summary-card">
      <h3>Crash/ANR</h3>
      <div class="value" style="color:{self.STATUS_COLORS['PASS'] if not self.crash_detected and not self.anr_detected else self.STATUS_COLORS['FAIL']}">
        {'CLEAN' if not self.crash_detected and not self.anr_detected else 'ISSUES'}
      </div>
      <div class="label">Crash: {crash_status} · ANR: {anr_status}</div>
    </div>
  </section>

  <!-- Step Timeline -->
  <section class="steps-section">
    <div class="section-title">
      <h2>📋 Step Timeline</h2>
      <span style="color:#64748b; font-size:13px;">Method: ⚡Cache=zero-token | 📋XML=UI tree | 🎯Semantic=text search | 👁️Vision=LLM fallback</span>
    </div>
    {''.join(step_cards) or '<p style="color:#64748b; text-align:center; padding:40px;">No steps executed.</p>'}
  </section>

  <!-- Logcat Analysis -->
  {logcat_html}

  <!-- Meta Details -->
  <details class="meta-section">
    <summary>🔧 Device & Config Details</summary>
    <pre>{device_json}</pre>
  </details>
  <details class="meta-section">
    <summary>📱 App Info</summary>
    <pre>{app_json}</pre>
  </details>
  <details class="meta-section">
    <summary>⚙️ Run Metadata</summary>
    <pre>{meta_json}</pre>
  </details>
</main>

<script>
// Click to zoom screenshot
document.querySelectorAll('.evidence-fig img').forEach(img => {{
  img.addEventListener('click', () => {{
    const overlay = document.createElement('div');
    overlay.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.95);z-index:9999;display:flex;align-items:center;justify-content:center;cursor:zoom-out;';
    overlay.innerHTML = `<img src="${{img.src}}" style="max-width:95%;max-height:95%;">`;
    overlay.onclick = () => overlay.remove();
    document.body.appendChild(overlay);
  }});
}});

// Keyboard navigation
document.addEventListener('keydown', (e) => {{
  if (e.key === 'Escape') {{
    document.querySelectorAll('[style*="z-index:9999"]').forEach(el => el.remove());
  }}
}});
</script>
</body>
</html>"""


def create_professional_report(
    skill_name: str,
    args: dict,
    run_dir: str | Path,
    profile_data: dict | None = None,
    embed_screenshots: bool = True,
) -> ProfessionalReport:
    """Factory function to create professional report."""
    return ProfessionalReport(
        skill_name=skill_name,
        args=args,
        run_dir=run_dir,
        profile_data=profile_data,
        embed_screenshots=embed_screenshots,
    )