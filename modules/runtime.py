"""Runtime otonom deterministik: observe → decide → act → verify.

Dipakai untuk goal navigasi seperti "buka Setelan lalu cari Tentang telepon".
Tidak memakai LLM: keputusan diambil dari UI hierarchy + aturan eksplisit
(cari target, tutup dialog aman, scroll, verifikasi). Ini yang membuat agent
bisa menangani app yang belum punya flow tanpa menebak-nebak.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from modules.errors import GoalError
from modules.flow import DISMISS_LABELS
from modules.logging import get_logger
from modules.memory import Memory


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_") or "goal"


def normalize_selectors(raw: Any) -> list[dict]:
    """Ubah target/success menjadi list selector dict.

    String     -> {"text": "..."} (coba exact, lalu contains)
    dict       -> {"text"|"desc"|"resource_id"|"contains": "..."}
    list       -> beberapa alternatif
    """
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else [raw]
    selectors: list[dict] = []
    for item in items:
        if isinstance(item, str):
            selector = {"text": item}
        elif isinstance(item, dict):
            selector = {
                key: item[key]
                for key in ("text", "desc", "resource_id", "contains")
                if item.get(key) is not None
            }
        else:
            raise GoalError(f"Selector tidak valid: {item!r}")
        if not selector:
            raise GoalError(f"Selector kosong: {item!r}")
        selectors.append(selector)
    return selectors


def _matches(element, selector: dict) -> bool:
    if "text" in selector and element.text != str(selector["text"]):
        if not selector.get("_fallback_contains"):
            return False
        if str(selector["text"]).lower() not in element.text.lower():
            return False
    if "desc" in selector and str(selector["desc"]).lower() not in element.desc.lower():
        return False
    if "resource_id" in selector and str(selector["resource_id"]) not in element.resource_id:
        return False
    if "contains" in selector:
        needle = str(selector["contains"]).lower()
        if needle not in f"{element.text} {element.desc}".lower():
            return False
    return True


def find_in(elements: list, selectors: list[dict]):
    for selector in selectors:
        for element in elements:
            if _matches(element, selector):
                return element
        if "text" in selector and "contains" not in selector:
            fallback = {**selector, "_fallback_contains": True}
            for element in elements:
                if _matches(element, fallback):
                    return element
    return None


def dismiss_hit(elements: list, labels: list[str] | None = None):
    labels = labels or DISMISS_LABELS
    for element in elements:
        label = (element.text or element.desc).strip()
        if not element.clickable or not label:
            continue
        lowered = label.lower()
        for target in labels:
            target = target.strip().lower()
            if not target:
                continue
            if len(target) <= 3:
                if lowered == target:
                    return element
            elif target in lowered:
                return element
    return None


class AutonomousRuntime:
    def __init__(self, ctx, memory: Memory | None = None):
        self.ctx = ctx
        self.cfg = ctx.cfg
        self.memory = memory
        self.logger = get_logger("runtime")

    def pursue(self, goal: dict) -> dict:
        name = str(goal.get("name") or "goal")
        self._started = time.time()
        targets = normalize_selectors(goal.get("target"))
        if not targets:
            raise GoalError("Goal butuh 'target' (teks/desc/id yang dicari).")
        success_specs = normalize_selectors(goal.get("success"))
        max_steps = max(1, int(goal.get("max_steps", 12)))
        max_scrolls = max(0, int(goal.get("max_scrolls", 5)))
        settle = max(0.2, float(goal.get("settle", 1.0)))
        scroll = bool(goal.get("scroll", True))
        screenshot = bool(goal.get("screenshot", True))
        labels = [str(x) for x in (goal.get("dismiss_labels") or DISMISS_LABELS)]
        start = time.time()
        deadline = start + max(5.0, float(goal.get("max_seconds", 120)))

        app = goal.get("app")
        goal_package = ""
        if app:
            package = app if isinstance(app, str) else str(app.get("package", ""))
            activity = None if isinstance(app, str) else app.get("activity")
            if not package:
                raise GoalError("Goal 'app' butuh package.")
            goal_package = package
            self.ctx.actions.open_app(package, activity)
            self.ctx.step(
                "Buka app",
                "PASS",
                f"{package} siap dinavigasi",
                [self.ctx.shot("goal_app_start")] if screenshot else [],
            )

        history: list[dict[str, Any]] = []
        scrolls = 0
        backtracks = 0
        max_backtracks = int(goal.get("max_backtracks", 1))

        for step in range(1, max_steps + 1):
            if time.time() > deadline:
                return self._finish(
                    name, "FAIL", history, screenshot,
                    f"melewati batas waktu {goal.get('max_seconds', 120)}s",
                )
            elements = self.ctx.perception.elements()
            current = self.ctx.device.current_app()

            if success_specs:
                hit = find_in(elements, success_specs)
                if hit is not None:
                    return self._finish(
                        name, "PASS", history, screenshot,
                        f"kondisi sukses terlihat: {hit.label!r}",
                    )

            target = find_in(elements, targets)
            if target is not None:
                label = target.label
                try:
                    self.ctx.actions.tap_element(target)
                except Exception as exc:  # noqa: BLE001
                    self._record_selector(current["package"], label, target, False)
                    history.append(
                        {"step": step, "decision": "tap_failed", "label": label,
                         "error": str(exc)}
                    )
                    self.ctx.step(
                        f"Langkah {step}: tap gagal", "FAIL",
                        f"{label!r}: {exc}",
                    )
                    return self._finish(
                        name, "FAIL", history, screenshot, f"tap {label!r} gagal: {exc}"
                    )

                self._record_selector(current["package"], label, target, True)
                history.append(
                    {
                        "step": step,
                        "decision": "tap",
                        "label": label,
                        "package": current["package"],
                        "center": list(target.center),
                    }
                )
                self.ctx.step(
                    f"Langkah {step}: tap {label!r}",
                    "INFO",
                    f"ditemukan di {current['package']} · {target.resource_id or target.cls}",
                )
                time.sleep(settle)

                if not success_specs:
                    return self._finish(
                        name, "PASS", history, screenshot,
                        f"target {label!r} berhasil ditekan",
                    )

                for _ in range(3):
                    if find_in(self.ctx.perception.elements(), success_specs) is not None:
                        return self._finish(
                            name, "PASS", history, screenshot,
                            f"target {label!r} ditekan dan layar tujuan terverifikasi",
                        )
                    time.sleep(settle)
                history.append({"step": step, "decision": "verify_pending"})
                continue

            dialog = dismiss_hit(elements, labels)
            if dialog is not None:
                label = (dialog.text or dialog.desc).strip()
                self.ctx.actions.tap_element(dialog)
                history.append({"step": step, "decision": "dismiss", "label": label})
                self.ctx.step(f"Langkah {step}: tutup dialog {label!r}", "INFO", "")
                time.sleep(settle * 0.6)
                continue

            if scroll and scrolls < max_scrolls:
                self.ctx.actions.swipe(str(goal.get("direction", "up")), scale=0.65)
                scrolls += 1
                history.append({"step": step, "decision": "scroll", "count": scrolls})
                self.ctx.step(
                    f"Langkah {step}: scroll {scrolls}/{max_scrolls}",
                    "INFO",
                    f"target belum terlihat · {current['package']}",
                )
                time.sleep(settle * 0.5)
                continue

            if backtracks < max_backtracks:
                if goal_package and current["package"] != goal_package:
                    history.append({"step": step, "decision": "back_skipped"})
                    return self._finish(
                        name, "FAIL", history, screenshot,
                        f"target tidak ditemukan dan app sudah tidak aktif "
                        f"({current['package']})",
                    )
                self.ctx.actions.press("back")
                backtracks += 1
                scrolls = 0
                history.append({"step": step, "decision": "back"})
                self.ctx.step(
                    f"Langkah {step}: back", "INFO", "target tidak ditemukan, coba level sebelumnya"
                )
                time.sleep(settle * 0.6)
                continue

            visible = self.ctx.perception.visible_texts(12)
            history.append({"step": step, "decision": "not_found", "visible": visible})
            return self._finish(
                name, "FAIL", history, screenshot,
                f"target tidak ditemukan. Teks terlihat: {visible}",
            )

        return self._finish(
            name, "FAIL", history, screenshot,
            f"tidak selesai dalam {max_steps} langkah",
        )

    # ---------------------------------------------------------------- helpers
    def _record_selector(self, package: str, label: str, element, success: bool) -> None:
        if self.memory is None:
            return
        try:
            self.memory.record_selector(
                package or "unknown",
                label[:80],
                {
                    "text": element.text,
                    "desc": element.desc,
                    "resource_id": element.resource_id,
                },
                success,
            )
        except Exception:  # noqa: BLE001 - cache tidak boleh menggagalkan goal
            pass

    def _finish(
        self,
        name: str,
        status: str,
        history: list[dict],
        screenshot: bool,
        detail: str,
    ) -> dict:
        evidence: list[str] = []
        if screenshot:
            try:
                evidence = [self.ctx.shot(f"goal_{_slug(name)}_{status.lower()}")]
            except Exception:  # noqa: BLE001
                evidence = []
        self.ctx.step(
            "Goal",
            status,
            f"{name}: {detail} · {len(history)} keputusan",
            evidence,
        )
        result = {
            "goal": name,
            "status": status,
            "detail": detail,
            "decisions": len(history),
            "history": history,
            "elapsed_seconds": round(time.time() - self._started, 1),
        }
        return json.loads(json.dumps(result, ensure_ascii=False, default=str))
