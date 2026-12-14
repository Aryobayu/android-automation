"""Run report: langkah, bukti screenshot/video, output JSON + HTML."""
from __future__ import annotations

import html
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

STATUS_COLORS = {
    "PASS": "#16a34a",
    "FAIL": "#dc2626",
    "INFO": "#2563eb",
    "SKIP": "#ca8a04",
}


@dataclass
class Step:
    name: str
    status: str = "INFO"
    detail: str = ""
    evidence: list[str] = field(default_factory=list)
    duration_ms: int = 0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class RunReport:
    def __init__(self, skill: str, args: dict, run_dir: str | Path):
        self.skill = skill
        self.args = args
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.started_at = time.time()
        self.started_iso = datetime.now().isoformat(timespec="seconds")
        self.steps: list[Step] = []
        self.meta: dict[str, Any] = {}

    def set_meta(self, **kwargs: Any) -> None:
        self.meta.update(kwargs)

    def add_step(
        self,
        name: str,
        status: str = "INFO",
        detail: str = "",
        evidence: list[str] | None = None,
        duration_ms: int = 0,
    ) -> None:
        self.steps.append(
            Step(
                name=name,
                status=status.upper(),
                detail=detail,
                evidence=evidence or [],
                duration_ms=duration_ms,
            )
        )

    def counts(self) -> dict[str, int]:
        counts = {"PASS": 0, "FAIL": 0, "INFO": 0, "SKIP": 0}
        for step in self.steps:
            counts[step.status] = counts.get(step.status, 0) + 1
        return counts

    def finish(self) -> tuple[Path, Path]:
        elapsed = round(time.time() - self.started_at, 1)
        payload = {
            "skill": self.skill,
            "args": self.args,
            "started_at": self.started_iso,
            "elapsed_seconds": elapsed,
            "counts": self.counts(),
            "meta": self.meta,
            "steps": [s.as_dict() for s in self.steps],
        }
        json_path = self.run_dir / "result.json"
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        html_path = self.run_dir / "report.html"
        html_path.write_text(self._render_html(elapsed), encoding="utf-8")
        return json_path, html_path

    # ------------------------------------------------------------------ render
    def _render_html(self, elapsed: float) -> str:
        counts = self.counts()
        chips = "".join(
            f'<span class="chip" style="background:{STATUS_COLORS.get(status, "#334155")}">'
            f"{status} {count}</span>"
            for status, count in counts.items()
            if count
        )

        step_blocks = []
        for index, step in enumerate(self.steps, 1):
            color = STATUS_COLORS.get(step.status, "#334155")
            evidence_html = []
            for item in step.evidence:
                safe = html.escape(item)
                if item.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    evidence_html.append(
                        f'<figure><img src="{safe}" alt="{safe}"><figcaption>{safe}</figcaption></figure>'
                    )
                elif item.lower().endswith((".mp4", ".webm")):
                    evidence_html.append(
                        f'<figure><video controls src="{safe}"></video><figcaption>{safe}</figcaption></figure>'
                    )
                else:
                    evidence_html.append(f'<p class="file">{safe}</p>')
            evidence = "".join(evidence_html)
            step_blocks.append(
                f"""
                <article class="step">
                  <div class="step-head">
                    <span class="badge" style="background:{color}">{html.escape(step.status)}</span>
                    <h3>{index}. {html.escape(step.name)}</h3>
                    <span class="dur">{step.duration_ms} ms</span>
                  </div>
                  {f'<p class="detail">{html.escape(step.detail)}</p>' if step.detail else ''}
                  {f'<div class="evidence">{evidence}</div>' if evidence else ''}
                </article>
                """
            )

        meta_json = html.escape(json.dumps(self.meta, ensure_ascii=False, indent=2))
        return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(self.skill)} — Deeps Phone Agent</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #0b1120; color: #e2e8f0;
         font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }}
  header {{ padding: 28px 32px; background: linear-gradient(135deg,#111827,#1e293b);
            border-bottom: 1px solid #334155; }}
  h1 {{ margin: 0 0 6px; font-size: 24px; }}
  .sub {{ color: #94a3b8; font-size: 14px; }}
  .chips {{ margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap; }}
  .chip {{ color: white; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  main {{ max-width: 1000px; margin: 0 auto; padding: 24px 20px 60px; }}
  .meta {{ background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
           padding: 16px; overflow: auto; font-size: 12px; color: #cbd5e1; }}
  .step {{ background: #0f172a; border: 1px solid #1e293b; border-radius: 12px;
           padding: 16px 18px; margin: 14px 0; }}
  .step-head {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  .step-head h3 {{ margin: 0; font-size: 16px; flex: 1; }}
  .badge {{ color: white; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; }}
  .dur {{ color: #64748b; font-size: 12px; }}
  .detail {{ color: #cbd5e1; margin: 8px 0 0; white-space: pre-wrap; }}
  .evidence {{ display: flex; gap: 14px; flex-wrap: wrap; margin-top: 12px; }}
  figure {{ margin: 0; max-width: 300px; }}
  figure img, figure video {{ width: 100%; border-radius: 8px; border: 1px solid #334155; }}
  figcaption {{ color: #64748b; font-size: 11px; margin-top: 4px; word-break: break-all; }}
  .file {{ color: #93c5fd; font-size: 12px; }}
</style>
</head>
<body>
<header>
  <h1>{html.escape(self.skill)}</h1>
  <div class="sub">Deeps Phone Agent · {html.escape(self.started_iso)} · {elapsed}s</div>
  <div class="chips">{chips}</div>
</header>
<main>
  <details class="meta"><summary>Device & args</summary><pre>{meta_json}</pre></details>
  {''.join(step_blocks) or '<p>Tidak ada langkah.</p>'}
</main>
</body>
</html>"""
