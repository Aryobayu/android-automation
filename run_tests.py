#!/usr/bin/env python3
"""Entry point: python run_tests.py — jalankan unit + live device tests."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
(ROOT / "reports").mkdir(exist_ok=True)
(ROOT / "screenshots").mkdir(exist_ok=True)

result = subprocess.run(
    [
        sys.executable,
        "-m",
        "pytest",
        "tests",
        "--html=reports/report.html",
        "--self-contained-html",
        "-v",
        "--tb=short",
    ],
    cwd=ROOT,
)
sys.exit(result.returncode)
