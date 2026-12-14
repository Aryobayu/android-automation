"""Skill: self-test semua jalur baru (browser, Termux, file, peluang)."""
from __future__ import annotations

import json
from pathlib import Path

from modules.browser import ChromeBrowser
from modules.files import DeviceFiles, create_zip
from modules.opportunities import fetch_freelancer, fetch_upwork
from modules.skills.base import skill
from modules.termux import TermuxRunner


@skill(
    "selftest.run",
    "Uji nyata CDP Chrome, Termux, unzip device, dan sumber peluang",
    "{}",
)
def selftest_run(ctx) -> str:
    results: dict = {}

    # 1. Chrome CDP -------------------------------------------------------
    browser = ChromeBrowser(ctx.device, ctx.cfg)
    try:
        meta = browser.navigate("https://example.com")
        text = browser.text(400)
        shot = Path(ctx.run_dir) / "screenshots" / "selftest_browser.png"
        browser.screenshot(shot)
        rel = str(shot.relative_to(ctx.run_dir))
        ok = (
            "example" in text.lower()
            or "example domain" in str(meta.get("title", "")).lower()
        ) and not meta.get("challenge")
        ctx.check(
            "Chrome CDP",
            ok,
            f"{meta.get('url')} · {meta.get('title')}",
            f"teks/challenge tidak sesuai: {text[:120]!r}",
            [rel],
        )
        results["browser"] = {"ok": ok, **meta, "screenshot": rel}

        # 2. Upwork lewat Chrome -----------------------------------------
        try:
            upwork = fetch_upwork(browser, ["android qa"], limit=5)
            ctx.step(
                "Upwork riset",
                "PASS" if upwork else "WARN",
                f"{len(upwork)} lowongan terbaca",
            )
            results["upwork"] = {"ok": bool(upwork), "count": len(upwork)}
        except Exception as exc:  # noqa: BLE001 - sumber eksternal
            ctx.step("Upwork riset", "WARN", str(exc)[:240])
            results["upwork"] = {"ok": False, "error": str(exc)[:240]}
    finally:
        browser.close()

    # 3. Termux -----------------------------------------------------------
    try:
        runner = TermuxRunner(ctx.device, ctx.cfg)
        termux = runner.run("echo selftest-ok && uname -s")
        ok = termux["status"] == 0 and "selftest-ok" in termux["output"]
        ctx.check(
            "Termux",
            ok,
            f"exit=0 · {termux['output'].strip()[:80]}",
            f"exit={termux['status']} · {termux['output'][:160]}",
        )
        results["termux"] = {"ok": ok, **termux}
    except Exception as exc:  # noqa: BLE001
        ctx.step("Termux", "FAIL", str(exc)[:300])
        results["termux"] = {"ok": False, "error": str(exc)[:300]}

    # 4. File zip di device ----------------------------------------------
    try:
        archive = create_zip(
            {"hello.txt": "halo-dari-selftest"},
            Path(ctx.run_dir) / "artifacts" / "selftest.zip",
        )
        files = DeviceFiles(ctx.device, ctx.cfg)
        extracted = files.extract(archive, engine="auto")
        content = files.read_text(f"{extracted['dest']}/hello.txt")
        ok = "halo-dari-selftest" in content
        ctx.check(
            "Unzip device",
            ok,
            f"{extracted['count']} file · engine={extracted['engine']} · "
            f"{extracted['dest']}",
            f"isi tidak cocok: {content[:120]!r}",
        )
        results["files"] = {"ok": ok, **extracted}
    except Exception as exc:  # noqa: BLE001
        ctx.step("Unzip device", "FAIL", str(exc)[:300])
        results["files"] = {"ok": False, "error": str(exc)[:300]}

    # 5. Freelancer API ---------------------------------------------------
    try:
        projects = fetch_freelancer(["android testing"], limit=5)
        ctx.step(
            "Freelancer API",
            "PASS" if projects else "WARN",
            f"{len(projects)} proyek publik terbaca",
        )
        results["freelancer"] = {"ok": bool(projects), "count": len(projects)}
    except Exception as exc:  # noqa: BLE001
        ctx.step("Freelancer API", "WARN", str(exc)[:240])
        results["freelancer"] = {"ok": False, "error": str(exc)[:240]}

    return json.dumps(results, ensure_ascii=False, indent=2)
