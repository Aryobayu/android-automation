#!/usr/bin/env python3
"""Deeps Phone Agent — CLI untuk mengontrol HP Android lewat wireless ADB.

Contoh:
    python agent.py doctor
    python agent.py see
    python agent.py skills
    python agent.py run demo.calculator
    python agent.py run qa.smoke --arg package=app.mihon
    python agent.py workflow run client_qa --arg package=app.mihon
    python agent.py goal "Tentang telepon" --app setelan
    python agent.py leads scan
    python agent.py ask "cek baterai dan storage"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.actions import Actions  # noqa: E402
from modules.browser import ChromeBrowser  # noqa: E402
from modules.config import load_config, project_path  # noqa: E402
from modules.connection import ConnectionManager  # noqa: E402
from modules.errors import AgentError  # noqa: E402
from modules.files import DeviceFiles  # noqa: E402
from modules.income import export_markdown, scan_leads  # noqa: E402
from modules.logging import configure_logging  # noqa: E402
from modules.memory import Memory  # noqa: E402
from modules.opportunities import scan_opportunities  # noqa: E402
from modules.perception import Perception  # noqa: E402
from modules.report import RunReport  # noqa: E402
from modules.skills.base import SKILLS, SkillContext, get_skill  # noqa: E402
from modules.termux import TermuxRunner  # noqa: E402
from modules.workflow import load_workflow, plan_workflow, workflows_dir  # noqa: E402
import modules.skills.agent  # noqa: E402,F401
import modules.skills.apps  # noqa: E402,F401
import modules.skills.demo  # noqa: E402,F401
import modules.skills.device_tools  # noqa: E402,F401
import modules.skills.flow  # noqa: E402,F401
import modules.skills.income  # noqa: E402,F401
import modules.skills.opportunities  # noqa: E402,F401
import modules.skills.qa  # noqa: E402,F401
import modules.skills.mihon  # noqa: E402,F401
import modules.skills.qa_profile  # noqa: E402,F401
import modules.skills.parallel  # noqa: E402,F401
import modules.skills.chrome_advanced  # noqa: E402,F401
import modules.skills.selftest  # noqa: E402,F401
import modules.skills.system  # noqa: E402,F401
import modules.skills.web  # noqa: E402,F401
import modules.skills.workflow  # noqa: E402,F401

APP_ALIASES = {
    "settings": ("com.android.settings", ".Settings"),
    "setelan": ("com.android.settings", ".Settings"),
    "pengaturan": ("com.android.settings", ".Settings"),
    "kalkulator": ("com.miui.calculator", ".cal.CalculatorActivity"),
    "calculator": ("com.miui.calculator", ".cal.CalculatorActivity"),
    "chrome": ("com.android.chrome", None),
    "tiktok": ("com.ss.android.ugc.trill", None),
    "whatsapp": ("com.whatsapp", None),
    "instagram": ("com.instagram.android", None),
    "mihon": ("app.mihon", None),
    "fdroid": ("org.fdroid.fdroid", None),
    "f-droid": ("org.fdroid.fdroid", None),
    "maps": ("com.google.android.apps.maps", None),
    "duolingo": ("com.duolingo", None),
    "termux": ("com.termux", None),
    "gmail": ("com.google.android.gm", None),
}


# --------------------------------------------------------------------- helpers
def parse_skill_args(pairs: list[str]) -> dict:
    result: dict = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"Format argumen harus key=value, bukan: {pair!r}")
        key, raw = pair.split("=", 1)
        value: object = raw
        if raw.lower() in {"true", "false"}:
            value = raw.lower() == "true"
        else:
            try:
                value = int(raw)
            except ValueError:
                try:
                    value = float(raw)
                except ValueError:
                    value = raw
        result[key] = value
    return result


def make_context(cfg: dict, skill_name: str, args: dict) -> tuple[SkillContext, object]:
    manager = ConnectionManager(cfg)
    device = manager.ensure_online()
    perception = Perception(device.d)
    actions = Actions(device, perception)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = ROOT / cfg["paths"]["runs"] / f"{stamp}_{skill_name.replace('.', '_')}"
    report = RunReport(skill_name, args, run_dir)
    health = device.health()
    report.set_meta(
        device={
            "model": health.model,
            "serial": health.serial,
            "android": health.android,
            "ip": health.ip,
            "battery": health.battery_level,
        }
    )
    return SkillContext(device, actions, perception, cfg, args, report, run_dir), device


def make_offline_context(cfg: dict, skill_name: str, args: dict) -> SkillContext:
    """Context untuk skill yang tidak butuh device (mis. income.scan)."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = ROOT / cfg["paths"]["runs"] / f"{stamp}_{skill_name.replace('.', '_')}"
    report = RunReport(skill_name, args, run_dir)
    report.set_meta(device={"mode": "offline", "reason": "skill tidak butuh device"})
    return SkillContext(None, None, None, cfg, args, report, run_dir)


def _record_run(cfg: dict, ctx: SkillContext, status: str, elapsed: float) -> None:
    """Simpan run + step ke SQLite. Kegagalan memory tidak boleh menggagalkan skill."""
    memory = None
    try:
        memory = Memory.from_config(cfg)
        run_id = ctx.run_dir.name
        memory.start_run(
            run_id=run_id,
            goal=str(ctx.args.get("goal", "")),
            workflow=ctx.report.skill,
            device_serial=str(cfg.get("device", {}).get("serial", "")),
            meta={"args": ctx.args},
        )
        for index, step in enumerate(ctx.report.steps, 1):
            memory.record_step(
                run_id=run_id,
                idx=index,
                name=step.name,
                action=ctx.report.skill,
                status=step.status,
                detail=step.detail,
                duration_ms=step.duration_ms,
                evidence=step.evidence,
            )
        memory.finish_run(
            run_id=run_id,
            status=status,
            meta={"elapsed_seconds": elapsed, "counts": ctx.report.counts()},
        )
    except Exception as exc:  # noqa: BLE001
        print(f"WARN memory: {exc}", file=sys.stderr)
    finally:
        if memory is not None:
            memory.close()


def run_skill(cfg: dict, skill_name: str, args: dict) -> int:
    try:
        spec = get_skill(skill_name)
    except KeyError as exc:
        print(f"ERROR: {exc}")
        return 2

    print(f"▶ {skill_name}  args={args}")
    if spec.requires_device:
        try:
            ctx, _device = make_context(cfg, skill_name, args)
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR koneksi device: {exc}")
            return 3
    else:
        ctx = make_offline_context(cfg, skill_name, args)

    started = time.time()
    output = ""
    failed = False
    try:
        output = spec.func(ctx) or ""
    except Exception as exc:  # noqa: BLE001 - semua error harus terekam di report
        failed = True
        error_text = traceback.format_exc()
        ctx.step("Exception", "FAIL", str(exc))
        output = error_text
        print(error_text, file=sys.stderr)
    elapsed = round(time.time() - started, 1)

    json_path, html_path = ctx.report.finish()
    counts = ctx.report.counts()
    failed = failed or counts.get("FAIL", 0) > 0
    _record_run(cfg, ctx, "FAIL" if failed else "PASS", elapsed)
    print(f"✔ selesai dalam {elapsed}s · {counts}")
    print(f"  report : {html_path}")
    print(f"  json   : {json_path}")
    if output:
        print("--- output ---")
        print(output)
    return 1 if failed else 0


# -------------------------------------------------------------------- commands
def cmd_doctor(cfg: dict) -> int:
    manager = ConnectionManager(cfg)
    device = manager.ensure_online()
    preflight = manager.preflight()
    health = device.health()
    apps = device.apps()
    payload = {
        "connected": True,
        "serial": cfg["device"]["serial"],
        "preflight": preflight,
        "health": health.as_dict(),
        "third_party_apps": len(apps),
        "uiautomator2_ready": True,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_preflight(cfg: dict) -> int:
    manager = ConnectionManager(cfg)
    result = manager.preflight()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_see(cfg: dict) -> int:
    manager = ConnectionManager(cfg)
    device = manager.ensure_online()
    perception = Perception(device.d)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = ROOT / cfg["paths"]["screenshots"] / f"see_{stamp}.png"
    device.screenshot(path)
    description = perception.describe()
    description["screenshot"] = str(path)
    print(json.dumps(description, ensure_ascii=False, indent=2))
    return 0


def cmd_web(
    cfg: dict, action: str, url: str, max_chars: int = 4000
) -> int:
    if action == "open":
        return run_skill(cfg, "web.open", {"url": url})
    if action == "read":
        return run_skill(cfg, "web.read", {"url": url, "max_chars": max_chars})
    if action == "shot":
        return run_skill(cfg, "web.shot", {"url": url})
    return 2


def cmd_opps(
    cfg: dict,
    action: str,
    sources: list[str] | None = None,
    queries: list[str] | None = None,
    dry_run: bool = False,
) -> int:
    if action != "scan":
        print("Aksi opps yang tersedia: scan")
        return 2
    args: dict = {}
    if sources:
        args["sources"] = sources
    if queries:
        args["queries"] = queries
    if dry_run:
        args["dry_run"] = True
    return run_skill(cfg, "opps.scan", args)


def cmd_files(
    cfg: dict,
    action: str,
    path: str,
    dest: str | None = None,
    engine: str = "auto",
) -> int:
    if action == "extract":
        args = {"archive": path, "engine": engine}
        if dest:
            args["dest"] = dest
        return run_skill(cfg, "files.extract", args)
    if action == "zarchiver":
        return run_skill(cfg, "files.zarchiver", {"path": path})
    print("Aksi files yang tersedia: extract, zarchiver")
    return 2


def cmd_termux(cfg: dict, command: str, timeout: int = 90) -> int:
    return run_skill(cfg, "termux.run", {"command": command, "timeout": timeout})


def cmd_selftest(cfg: dict) -> int:
    return run_skill(cfg, "selftest.run", {})


def cmd_skills() -> int:
    print(f"{'SKILL':28} PARAMS")
    print("-" * 90)
    for name in sorted(SKILLS):
        spec = SKILLS[name]
        print(f"{name:28} {spec.params:28} {spec.description}")
    return 0


def resolve_app(name: str) -> tuple[str, str | None]:
    key = name.strip().lower()
    if key in APP_ALIASES:
        return APP_ALIASES[key]
    for alias, target in APP_ALIASES.items():
        if alias in key:
            return target
    if re.fullmatch(r"[a-zA-Z0-9_]+(\.[a-zA-Z0-9_]+)+", key):
        return key, None
    raise KeyError(
        f"App '{name}' tidak dikenal. Alias: {', '.join(sorted(APP_ALIASES))}"
    )


def cmd_ask(cfg: dict, goal: str) -> int:
    text = goal.lower().strip()

    # URL paling awal supaya "buka https://..." tidak dianggap nama app.
    url_match = re.search(r"https?://\S+", goal, re.I)
    if url_match:
        url = url_match.group(0).rstrip(".,)")
        if "screenshot" in text or "shot" in text:
            return run_skill(cfg, "web.shot", {"url": url})
        return run_skill(cfg, "web.read", {"url": url})

    if any(
        k in text
        for k in ("peluang", "proyek freelance", "cari proyek", "scan upwork", "riset upwork")
    ):
        return run_skill(cfg, "opps.scan", {})

    match = re.search(r"(?:ekstrak|unzip)\s+(\S+)", text)
    if match:
        return run_skill(cfg, "files.extract", {"archive": match.group(1)})

    match = re.search(r"^(?:termux|shell)\s+(.+)$", goal, re.I | re.S)
    if match:
        return run_skill(cfg, "termux.run", {"command": match.group(1).strip()})

    if any(k in text for k in ["baterai", "battery", "kesehatan", "health", "storage", "penyimpanan"]):
        return run_skill(cfg, "system.health", {})
    if any(k in text for k in ["notifikasi", "notification"]):
        return run_skill(cfg, "system.notifications", {})
    if any(k in text for k in ["rekam", "record", "video"]):
        match = re.search(r"(\d+)\s*(detik|second|s)", text)
        seconds = int(match.group(1)) if match else 10
        return run_skill(cfg, "system.record", {"seconds": seconds})
    if any(k in text for k in ["screenshot", "tangkapan", "layar"]):
        return run_skill(cfg, "system.screenshot", {})

    if any(k in text for k in ["lead", "lowongan", "income", "cari kerja", "freelance"]):
        sources = None
        match = re.search(r"(?:lead|scan)\s+(remoteok|remotive|weworkremotely)", text)
        if match:
            sources = [match.group(1)]
        args = {"sources": sources} if sources else {}
        return run_skill(cfg, "income.scan", args)

    match = re.search(r"workflow\s+([a-zA-Z0-9_-]+)", text)
    if match:
        return run_skill(cfg, "workflow.run", {"name": match.group(1)})

    match = re.search(r"(?:cari|navigasi|navigate|go to)\s+(.+?)\s+di\s+(.+)", text)
    if match:
        target, app_name = match.group(1).strip(), match.group(2).strip()
        try:
            package, activity = resolve_app(app_name)
        except KeyError as exc:
            print(exc)
            return 2
        args = {"package": package, "target": target}
        if activity:
            args["activity"] = activity
        return run_skill(cfg, "agent.pursue", args)

    match = re.search(r"(?:buka|open|jalankan|launch)\s+(.+)", text)
    if match:
        try:
            package, activity = resolve_app(match.group(1))
        except KeyError as exc:
            print(exc)
            return 2
        args = {"package": package}
        if activity:
            args["activity"] = activity
        return run_skill(cfg, "apps.open", args)

    if any(k in text for k in ["tour", "tur", "setelan", "settings", "pengaturan"]):
        return run_skill(cfg, "demo.settings_tour", {})
    if any(k in text for k in ["kalkulator", "calculator", "hitung"]):
        return run_skill(cfg, "demo.calculator", {})

    if any(k in text for k in ["test", "qa", "smoke"]):
        match = re.search(r"(?:test|qa|smoke)\s+(?:app\s+)?([a-zA-Z0-9_.]+)", text)
        if match:
            try:
                package, activity = resolve_app(match.group(1))
            except KeyError as exc:
                print(exc)
                return 2
            args = {"package": package}
            if activity:
                args["activity"] = activity
            return run_skill(cfg, "qa.smoke", args)
        print("Sebutkan app yang mau dites, contoh: test mihon")
        return 2

    print("Belum paham maksudnya. Contoh perintah:")
    print("  cek baterai dan storage")
    print("  buka kalkulator")
    print("  test mihon")
    print("  rekam 10 detik")
    print("  tour setelan")
    print("  cari tentang telepon di setelan")
    print("  workflow client_qa")
    print("  scan lowongan qa")
    print("  scan peluang freelance")
    print("  buka https://example.com")
    print("  screenshot")
    print("  ekstrak bundle.zip")
    print("  termux echo halo")
    print("Skill lengkap: python agent.py skills")
    return 2


def cmd_workflow(
    cfg: dict,
    action: str,
    name: str | None = None,
    arg_pairs: list[str] | None = None,
    resume: bool = False,
    dry_run: bool = False,
) -> int:
    if action == "list":
        directory = workflows_dir(cfg)
        rows = []
        for path in sorted(directory.glob("*.y*ml")):
            try:
                spec = load_workflow(cfg, str(path))
            except AgentError as exc:
                rows.append((path.stem, "!", str(exc)))
                continue
            rows.append(
                (
                    spec.get("name", path.stem),
                    len(spec["steps"]),
                    spec.get("description", ""),
                )
            )
        print(f"{'WORKFLOW':24} {'STEPS':>5}  DESCRIPTION")
        print("-" * 90)
        for row in rows:
            print(f"{str(row[0]):24} {str(row[1]):>5}  {row[2]}")
        return 0

    if not name:
        print("Sebutkan nama workflow. Contoh: python agent.py workflow plan client_qa")
        return 2

    if action == "plan":
        spec = load_workflow(cfg, name)
        args = parse_skill_args(arg_pairs or [])
        print(json.dumps(plan_workflow(spec, args), ensure_ascii=False, indent=2))
        return 0

    if action == "run":
        args = parse_skill_args(arg_pairs or [])
        args["name"] = name
        args["resume"] = resume
        args["dry_run"] = dry_run
        return run_skill(cfg, "workflow.run", args)

    return 2


def cmd_goal(cfg: dict, target: str, app_name: str, success: str | None, max_steps: int, scroll: bool) -> int:
    try:
        package, activity = resolve_app(app_name)
    except KeyError as exc:
        print(exc)
        return 2
    args = {
        "package": package,
        "target": target,
        "max_steps": max_steps,
        "scroll": scroll,
        "name": f"Cari {target}",
    }
    if activity:
        args["activity"] = activity
    if success:
        args["success"] = success
    return run_skill(cfg, "agent.pursue", args)


def cmd_leads(
    cfg: dict,
    action: str,
    source: list[str] | None = None,
    dry_run: bool = False,
    limit: int = 20,
    status: str | None = None,
    out: str | None = None,
    lead_id: str | None = None,
    notes: str = "",
) -> int:
    memory = Memory.from_config(cfg)
    try:
        if action == "scan":
            result = scan_leads(cfg, memory, sources=source, dry_run=dry_run)
            print(
                f"🔎 {result['scanned']} lowongan · {result['new']} lead baru · "
                f"{result['duplicates']} duplikat · {len(result['errors'])} error"
            )
            for error in result["errors"]:
                print(f"  ! {error['source']}: {error['error'][:160]}")
            for lead in result["leads"][:10]:
                print(
                    f"  [{lead['score']:>2}] {lead['source']:<15} "
                    f"{(lead['company'] or '-')[:22]:<22} {lead['title'][:64]}"
                )
            if dry_run:
                print("(dry-run: tidak disimpan ke database)")
            return 0

        if action == "list":
            leads = memory.list_leads(status=status, limit=limit)
            if not leads:
                print("Belum ada lead. Jalankan: python agent.py leads scan")
                return 0
            print(f"{'SCORE':>5}  {'SOURCE':<15} {'STATUS':<11} {'COMPANY':<24} TITLE")
            print("-" * 110)
            for lead in leads:
                print(
                    f"{lead.get('score', 0):>5}  {lead['source']:<15} "
                    f"{lead['status']:<11} {(lead.get('company') or '-')[:24]:<24} "
                    f"{lead['title'][:60]}"
                )
                print(f"       id={lead['id']}  {lead['url'][:100]}")
            return 0

        if action == "export":
            leads = memory.list_leads(status=status, limit=limit)
            portfolio = str(
                (cfg.get("income", {}).get("leads") or {}).get("portfolio_url", "")
            )
            markdown = export_markdown(leads, limit=limit, portfolio_url=portfolio)
            target = Path(out) if out else project_path(
                cfg, cfg["paths"]["artifacts"], f"leads_{datetime.now():%Y%m%d_%H%M}.md"
            )
            if not target.is_absolute():
                target = Path.cwd() / target
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(markdown, encoding="utf-8")
            print(f"📄 {len(leads[:limit])} lead → {target}")
            return 0

        if action == "mark":
            if not lead_id:
                print("Butuh lead id. Lihat: python agent.py leads list")
                return 2
            memory.mark_lead(lead_id, status or "contacted", notes)
            print(f"✅ lead {lead_id} → {status or 'contacted'}")
            return 0
    finally:
        memory.close()
    return 2


def cmd_history(cfg: dict, limit: int) -> int:
    memory = Memory.from_config(cfg)
    try:
        runs = memory.recent_runs(limit=limit)
    finally:
        memory.close()
    print(json.dumps(runs, ensure_ascii=False, indent=2))
    return 0


def cmd_jobs(cfg: dict, once: bool = True) -> int:
    jobs = [job for job in cfg.get("jobs", []) if job.get("enabled")]
    if not jobs:
        print("Tidak ada job aktif. Set jobs[].enabled: true di config.yaml.")
        return 0
    codes = []
    for job in jobs:
        print(f"⏰ job: {job.get('name', job['skill'])}")
        codes.append(run_skill(cfg, job["skill"], job.get("args", {})))
    return max(codes) if codes else 0


def cmd_daemon(cfg: dict, interval: int) -> int:
    jobs = [job for job in cfg.get("jobs", []) if job.get("enabled")]
    if not jobs:
        print("Tidak ada job enabled di config.yaml.")
        return 0

    state_path = Path(cfg["paths"]["runs"]) / ".daemon_state.json"
    try:
        last_run: dict[str, float] = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        last_run = {}
    for job in jobs:
        last_run.setdefault(job.get("name", job["skill"]), 0.0)

    print(f"Daemon aktif · tick {interval}s · {len(jobs)} job")
    for job in jobs:
        print(f"  - {job.get('name', job['skill'])}: tiap {job.get('every_minutes', 60)} menit")

    try:
        while True:
            now = time.time()
            for job in jobs:
                key = job.get("name", job["skill"])
                due_seconds = float(job.get("every_minutes", 60)) * 60
                if now - last_run.get(key, 0.0) >= due_seconds:
                    print(f"⏰ {key} ({job['skill']})", flush=True)
                    run_skill(cfg, job["skill"], job.get("args", {}))
                    last_run[key] = time.time()
                    state_path.parent.mkdir(parents=True, exist_ok=True)
                    state_path.write_text(
                        json.dumps(last_run, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
            time.sleep(max(15, interval))
    except KeyboardInterrupt:
        print("\nDaemon dihentikan.")
        return 0


# ------------------------------------------------------------------------ main
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent.py",
        description="Deeps Phone Agent — kontrol HP Android via wireless ADB",
    )
    parser.add_argument("--config", default=str(ROOT / "config.yaml"))
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Cek koneksi + kesehatan device")
    sub.add_parser("preflight", help="Cek koneksi, baterai, storage sebelum run")
    sub.add_parser("see", help="Ambil screenshot + ringkasan UI")
    sub.add_parser("selftest", help="Uji CDP Chrome, Termux, unzip, sumber peluang")
    sub.add_parser("skills", help="Daftar skill")

    web_parser = sub.add_parser("web", help="Baca halaman di Chrome HP (CDP)")
    web_sub = web_parser.add_subparsers(dest="web_command", required=True)
    web_open = web_sub.add_parser("open", help="Buka URL + screenshot")
    web_open.add_argument("url")
    web_read = web_sub.add_parser("read", help="Baca teks halaman")
    web_read.add_argument("url")
    web_read.add_argument("--chars", type=int, default=4000)
    web_shot = web_sub.add_parser("shot", help="Screenshot halaman")
    web_shot.add_argument("url")

    opps_parser = sub.add_parser("opps", help="Riset peluang freelance")
    opps_sub = opps_parser.add_subparsers(dest="opps_command", required=True)
    opps_scan = opps_sub.add_parser("scan", help="Scan Freelancer + Upwork")
    opps_scan.add_argument("--source", action="append", default=[])
    opps_scan.add_argument("--query", action="append", default=[])
    opps_scan.add_argument("--dry-run", action="store_true")

    files_parser = sub.add_parser("files", help="Kelola berkas di device")
    files_sub = files_parser.add_subparsers(dest="files_command", required=True)
    files_extract = files_sub.add_parser("extract", help="Ekstrak zip di device")
    files_extract.add_argument("archive")
    files_extract.add_argument("--dest", default=None)
    files_extract.add_argument(
        "--engine", choices=["auto", "device", "host"], default="auto"
    )
    files_zarch = files_sub.add_parser("zarchiver", help="Buka arsip di ZArchiver")
    files_zarch.add_argument("path")

    termux_parser = sub.add_parser("termux", help="Jalankan perintah di Termux")
    termux_sub = termux_parser.add_subparsers(dest="termux_command", required=True)
    termux_run = termux_sub.add_parser("run", help="Eksekusi shell di Termux")
    termux_run.add_argument("shell_command", nargs="+")
    termux_run.add_argument("--timeout", type=int, default=90)

    run_parser = sub.add_parser("run", help="Jalankan satu skill")
    run_parser.add_argument("skill")
    run_parser.add_argument("--arg", action="append", default=[], metavar="K=V")

    ask_parser = sub.add_parser("ask", help="Jalankan skill dari kalimat biasa")
    ask_parser.add_argument("goal", nargs="+")

    workflow_parser = sub.add_parser("workflow", help="Workflow YAML")
    workflow_sub = workflow_parser.add_subparsers(dest="workflow_command", required=True)
    workflow_sub.add_parser("list", help="Daftar workflow")
    plan_parser = workflow_sub.add_parser("plan", help="Tampilkan rencana tanpa eksekusi")
    plan_parser.add_argument("name")
    plan_parser.add_argument("--arg", action="append", default=[], metavar="K=V")
    run_wf = workflow_sub.add_parser("run", help="Jalankan workflow")
    run_wf.add_argument("name")
    run_wf.add_argument("--arg", action="append", default=[], metavar="K=V")
    run_wf.add_argument("--resume", action="store_true", help="Lanjutkan checkpoint")
    run_wf.add_argument("--dry-run", action="store_true", help="Hanya rencana")

    goal_parser = sub.add_parser("goal", help="Navigasi otonom ke target di app")
    goal_parser.add_argument("target")
    goal_parser.add_argument("--app", required=True, help="Alias atau package")
    goal_parser.add_argument("--success", default=None, help="Teks verifikasi tujuan")
    goal_parser.add_argument("--max-steps", type=int, default=12)
    goal_parser.add_argument("--no-scroll", dest="scroll", action="store_false", default=True)

    leads_parser = sub.add_parser("leads", help="Lead QA untuk monetisasi")
    leads_sub = leads_parser.add_subparsers(dest="leads_command", required=True)
    lead_scan = leads_sub.add_parser("scan", help="Scan sumber lowongan")
    lead_scan.add_argument("--source", action="append", default=[], help="remoteok/remotive/weworkremotely")
    lead_scan.add_argument("--dry-run", action="store_true")
    lead_list = leads_sub.add_parser("list", help="Daftar lead")
    lead_list.add_argument("--limit", type=int, default=20)
    lead_list.add_argument("--status", default=None)
    lead_export = leads_sub.add_parser("export", help="Ekspor lead + draft outreach ke Markdown")
    lead_export.add_argument("--out", default=None)
    lead_export.add_argument("--limit", type=int, default=20)
    lead_export.add_argument("--status", default="new")
    lead_mark = leads_sub.add_parser("mark", help="Ubah status lead")
    lead_mark.add_argument("lead_id")
    lead_mark.add_argument("--status", default="contacted")
    lead_mark.add_argument("--notes", default="")

    history_parser = sub.add_parser("history", help="Riwayat run dari SQLite")
    history_parser.add_argument("--limit", type=int, default=10)

    jobs_parser = sub.add_parser("jobs", help="Jalankan job terjadwal sekali")
    jobs_parser.add_argument("--once", action="store_true", default=True)

    daemon_parser = sub.add_parser("daemon", help="Loop job terjadwal")
    daemon_parser.add_argument("--interval", type=int, default=300)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
    except AgentError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return 2
    configure_logging(project_path(cfg, cfg["agent"]["log_dir"]))

    if args.command == "doctor":
        return cmd_doctor(cfg)
    if args.command == "preflight":
        return cmd_preflight(cfg)
    if args.command == "see":
        return cmd_see(cfg)
    if args.command == "selftest":
        return cmd_selftest(cfg)
    if args.command == "web":
        return cmd_web(
            cfg,
            args.web_command,
            args.url,
            max_chars=getattr(args, "chars", 4000),
        )
    if args.command == "opps":
        return cmd_opps(
            cfg,
            args.opps_command,
            sources=args.source or None,
            queries=args.query or None,
            dry_run=args.dry_run,
        )
    if args.command == "files":
        return cmd_files(
            cfg,
            args.files_command,
            path=getattr(args, "archive", None) or getattr(args, "path", ""),
            dest=getattr(args, "dest", None),
            engine=getattr(args, "engine", "auto"),
        )
    if args.command == "termux":
        return cmd_termux(
            cfg, " ".join(args.shell_command), timeout=max(10, args.timeout)
        )
    if args.command == "skills":
        return cmd_skills()
    if args.command == "run":
        return run_skill(cfg, args.skill, parse_skill_args(args.arg))
    if args.command == "ask":
        return cmd_ask(cfg, " ".join(args.goal))
    if args.command == "workflow":
        return cmd_workflow(
            cfg,
            args.workflow_command,
            name=getattr(args, "name", None),
            arg_pairs=getattr(args, "arg", []),
            resume=getattr(args, "resume", False),
            dry_run=getattr(args, "dry_run", False),
        )
    if args.command == "goal":
        return cmd_goal(
            cfg,
            args.target,
            args.app,
            args.success,
            args.max_steps,
            args.scroll,
        )
    if args.command == "leads":
        return cmd_leads(
            cfg,
            args.leads_command,
            source=args.source if getattr(args, "source", None) else None,
            dry_run=getattr(args, "dry_run", False),
            limit=getattr(args, "limit", 20),
            status=getattr(args, "status", None),
            out=getattr(args, "out", None),
            lead_id=getattr(args, "lead_id", None),
            notes=getattr(args, "notes", ""),
        )
    if args.command == "history":
        return cmd_history(cfg, max(1, args.limit))
    if args.command == "jobs":
        return cmd_jobs(cfg, once=True)
    if args.command == "daemon":
        return cmd_daemon(cfg, max(30, args.interval))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
