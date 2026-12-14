"""Mini DSL untuk automation: langkah YAML/JSON yang bisa dijalankan agent."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

DISMISS_LABELS = [
    "izinkan",
    "allow",
    "while using the app",
    "selama menggunakan aplikasi",
    "hanya kali ini",
    "only this time",
    "ok",
    "oke",
    "mengerti",
    "got it",
    "not now",
    "nanti",
    "tidak sekarang",
    "lanjutkan",
    "continue",
    "accept",
    "setuju",
    "i agree",
    "skip",
    "lewati",
    "tutup",
    "close",
]


class FlowError(RuntimeError):
    pass


VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def render(value: Any, variables: dict) -> Any:
    if not isinstance(value, str):
        return value

    def replace(match: re.Match) -> str:
        key = match.group(1)
        if key not in variables:
            raise FlowError(f"Variabel '{key}' tidak diberikan (pakai --arg {key}=...)")
        return str(variables[key])

    return VAR_RE.sub(replace, value)


def load_flow(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise FlowError(f"Flow tidak ditemukan: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        import yaml

        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict) or "steps" not in data:
        raise FlowError("Flow harus berupa object dengan key 'steps'.")
    if not isinstance(data["steps"], list):
        raise FlowError("'steps' harus berupa list.")
    return data


def execute_flow(ctx, flow: dict) -> dict:
    steps = flow["steps"]
    continue_on_error = bool(flow.get("continue_on_error", False))
    results = []
    ok_count = 0

    for index, raw_step in enumerate(steps, 1):
        if not isinstance(raw_step, dict):
            raise FlowError(f"Step {index} bukan object.")
        action = str(raw_step.get("action", "")).strip()
        if not action:
            raise FlowError(f"Step {index} tidak punya 'action'.")
        name = render(raw_step.get("name") or f"{index}. {action}", ctx.args)
        started = time.time()
        try:
            detail, evidence = run_action(ctx, action, raw_step)
            elapsed_ms = int((time.time() - started) * 1000)
            ctx.step(name, "PASS", detail, evidence, elapsed_ms)
            results.append({"step": name, "action": action, "status": "PASS", "detail": detail})
            ok_count += 1
        except Exception as exc:  # noqa: BLE001
            elapsed_ms = int((time.time() - started) * 1000)
            ctx.step(name, "FAIL", str(exc), [], elapsed_ms)
            results.append({"step": name, "action": action, "status": "FAIL", "detail": str(exc)})
            if not continue_on_error:
                break

    return {
        "flow": flow.get("name", "unnamed"),
        "total": len(steps),
        "executed": len(results),
        "passed": ok_count,
        "status": "PASS" if ok_count == len(steps) else "FAIL",
        "results": results,
    }


def _require(step: dict, key: str) -> Any:
    if key not in step:
        raise FlowError(f"Aksi '{step.get('action')}' butuh field '{key}'.")
    return step[key]


def _selector(step: dict, args: dict) -> dict:
    """Ambil selector dari step (text/desc/id/contains) setelah render variabel."""
    selector: dict[str, Any] = {}
    if step.get("text") is not None:
        selector["text"] = render(step["text"], args)
    if step.get("desc") is not None:
        selector["desc"] = render(step["desc"], args)
    if step.get("resource_id") is not None:
        selector["resource_id"] = render(step["resource_id"], args)
    if step.get("contains") is not None:
        selector["contains"] = render(step["contains"], args)
    if not selector:
        raise FlowError(
            f"Aksi '{step.get('action')}' butuh salah satu: text, desc, resource_id, contains."
        )
    return selector


def _label_matches(target: str, label: str) -> bool:
    target = target.strip().lower()
    label = label.strip().lower()
    if not label:
        return False
    if len(target) <= 3:
        return label == target
    return target in label


def dismiss_visible_dialog(
    ctx,
    labels: list[str] | None = None,
    max_taps: int = 3,
    settle: float = 0.6,
) -> list[str]:
    """Tap tombol dialog sistem yang aman (Allow/OK/Nanti/...). Return label yang ditutup."""
    labels = labels or DISMISS_LABELS
    dismissed: list[str] = []
    for _ in range(max(1, max_taps)):
        hit = None
        for element in ctx.perception.elements():
            label = element.text or element.desc
            if not element.clickable or not label:
                continue
            if any(_label_matches(str(target), label) for target in labels):
                hit = element
                break
        if hit is None:
            break
        ctx.actions.tap_element(hit)
        dismissed.append((hit.text or hit.desc).strip())
        time.sleep(settle)
    return dismissed


def find_element(ctx, step: dict, args: dict):
    """Cari elemen; kalau tidak ada dan scroll aktif, gulir lalu cari lagi."""
    selector = _selector(step, args)
    max_scrolls = max(0, int(step.get("max_scrolls", 5)))
    direction = str(step.get("direction", "up"))
    do_scroll = bool(step.get("scroll", True))

    for attempt in range(max_scrolls + 1):
        element = ctx.perception.find(**selector)
        if element is not None:
            return element
        if not do_scroll or attempt >= max_scrolls:
            break
        ctx.actions.swipe(direction, scale=float(step.get("scale", 0.7)))
        time.sleep(float(step.get("settle", 0.6)))
    return None


def run_action(ctx, action: str, step: dict) -> tuple[str, list[str]]:
    args = ctx.args

    if action == "open_app":
        package = render(_require(step, "package"), args)
        activity = render(step.get("activity"), args) if step.get("activity") else None
        ctx.actions.open_app(package, activity)
        return f"{package} terbuka", []

    if action == "tap_text":
        text = render(_require(step, "text"), args)
        contains = bool(step.get("contains", False))
        ctx.actions.tap_text(text, timeout=float(step.get("timeout", 8)), contains=contains)
        return f"tap text={text!r}", []

    if action == "tap_desc":
        desc = render(_require(step, "desc"), args)
        ctx.actions.tap_desc(desc, timeout=float(step.get("timeout", 8)))
        return f"tap desc={desc!r}", []

    if action == "tap_id":
        resource_id = render(_require(step, "resource_id"), args)
        ctx.actions.tap_id(resource_id, timeout=float(step.get("timeout", 8)))
        return f"tap id={resource_id}", []

    if action == "tap_xy":
        ctx.actions.tap_xy(int(step["x"]), int(step["y"]))
        return f"tap ({step['x']},{step['y']})", []

    if action == "type_text":
        text = render(_require(step, "text"), args)
        ctx.actions.type_text(text, clear=bool(step.get("clear", True)))
        return "input teks", []

    if action == "swipe":
        ctx.actions.swipe(str(step.get("direction", "up")), scale=float(step.get("scale", 0.7)))
        return f"swipe {step.get('direction', 'up')}", []

    if action == "scroll":
        ctx.actions.scroll(str(step.get("direction", "up")), int(step.get("steps", 1)))
        return f"scroll {step.get('direction', 'up')} x{step.get('steps', 1)}", []

    if action == "press":
        key = str(step.get("key", "back"))
        ctx.actions.press(key)
        return f"press {key}", []

    if action in {"wait", "sleep"}:
        seconds = min(float(_require(step, "seconds")), 60.0)
        time.sleep(seconds)
        return f"tunggu {seconds}s", []

    if action == "wait_text":
        text = render(_require(step, "text"), args)
        ok = ctx.actions.wait_text(text, float(step.get("timeout", 8)), bool(step.get("contains", False)))
        if not ok:
            raise FlowError(f"teks {text!r} tidak muncul")
        return f"teks {text!r} muncul", []

    if action == "assert_text":
        text = render(_require(step, "text"), args)
        contains = bool(step.get("contains", False))
        ok = (
            ctx.perception.exists_contains(text)
            if contains
            else ctx.perception.exists_text(text)
        )
        if not ok:
            raise FlowError(f"assert gagal: teks {text!r} tidak ditemukan")
        return f"teks {text!r} terverifikasi", []

    if action == "assert_id":
        resource_id = render(_require(step, "resource_id"), args)
        info = ctx.actions.element_info(resource_id)
        value = (info.get("text") or info.get("contentDescription") or "")
        if step.get("contains") is not None:
            expected = render(str(step["contains"]), args)
            if expected not in value:
                raise FlowError(f"assert gagal: {value!r} tidak mengandung {expected!r}")
        return f"id {resource_id} = {value!r}", []

    if action == "screenshot":
        name = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(step.get("name", f"shot_{int(time.time())}")))
        path = ctx.shot(name)
        return f"screenshot {name}", [path]

    if action == "home":
        ctx.device.wake()
        return "home", []

    if action == "log":
        message = render(str(step.get("message", "")), args)
        return message, []

    if action in {"tap_find", "scroll_to"}:
        element = find_element(ctx, step, args)
        if element is None:
            raise FlowError(f"elemen tidak ditemukan: {_selector(step, args)}")
        ctx.actions.tap_element(element)
        return f"tap {element.label!r} di {element.center}", []

    if action == "dismiss_dialogs":
        labels = [str(x) for x in step.get("labels", DISMISS_LABELS)]
        dismissed = dismiss_visible_dialog(
            ctx,
            labels=labels,
            max_taps=max(1, int(step.get("max", 3))),
            settle=float(step.get("settle", 0.6)),
        )
        if dismissed:
            return f"dialog ditutup: {', '.join(dismissed)}", []
        return "tidak ada dialog", []

    if action == "assert_current_app":
        expected = render(_require(step, "package"), args)
        current = ctx.device.current_app()["package"]
        if current != expected:
            raise FlowError(f"assert app gagal: {current!r} != {expected!r}")
        return f"app aktif {expected}", []

    if action == "wait_stable":
        timeout = min(float(step.get("timeout", 10)), 60.0)
        interval = max(0.2, float(step.get("interval", 0.4)))
        deadline = time.time() + timeout
        last = ""
        stable = 0
        while time.time() < deadline:
            digest = hashlib.sha1(
                ctx.device.d.dump_hierarchy().encode("utf-8")
            ).hexdigest()
            stable = stable + 1 if digest == last else 0
            if stable >= 2:
                return f"UI stabil setelah {stable} cek", []
            last = digest
            time.sleep(interval)
        raise FlowError(f"UI tidak stabil dalam {timeout}s")

    raise FlowError(f"Aksi '{action}' belum didukung.")
