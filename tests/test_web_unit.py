"""Unit tests untuk browser/CDP, file, Termux, dan riset peluang."""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from modules.browser import detect_challenge, validate_url
from modules.config import load_config
from modules.errors import SafetyViolation
from modules.files import create_zip
from modules.opportunities import (
    clean_job_url,
    normalize_freelancer,
    parse_upwork_article,
    score_opportunity,
    upwork_job_id,
)
from modules.safety import SafetyPolicy
from modules.termux import render_script

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT / "config.yaml")


def test_url_policy_allows_web_and_blocks_dangerous_schemes():
    assert validate_url("https://example.com", CFG).startswith("https")
    with pytest.raises(SafetyViolation):
        validate_url("file:///sdcard/secret.txt", CFG)
    with pytest.raises(SafetyViolation):
        validate_url("javascript:alert(1)", CFG)
    with pytest.raises(SafetyViolation):
        validate_url("https://id.dana.id/login", CFG)
    with pytest.raises(SafetyViolation):
        validate_url("https://accounts.google.com/signin", CFG)


def test_shell_policy_blocks_destructive_commands():
    policy = SafetyPolicy(CFG)
    assert policy.check_shell("echo halo").allowed
    assert not policy.check_shell("rm -rf /").allowed
    assert not policy.check_shell("reboot").allowed
    assert not policy.check_shell("pm uninstall app.mihon").allowed


def test_challenge_detection():
    assert detect_challenge("Just a moment...", "Checking your browser") == "just a moment"
    assert detect_challenge("Attention Required! | Cloudflare", "") == "attention required"
    assert detect_challenge("Upwork", "Search freelance jobs") == ""


def test_upwork_article_parser():
    article = {
        "text": (
            "Posted 2 days ago\n"
            "Mobile App QA Tester\n"
            "Hourly: $20.00 - $25.00\n"
            "Intermediate\n"
            "Est. time: 1 to 3 months\n"
            "We need a tester for an Android app. Report bugs and crashes."
        ),
        "links": [
            {
                "text": "Mobile App QA Tester",
                "href": "https://www.upwork.com/jobs/Mobile-QA_~0123/?referrer_url_path=/nx/search/jobs/",
            }
        ],
    }
    parsed = parse_upwork_article(article, "android qa")
    assert parsed is not None
    assert parsed["title"] == "Mobile App QA Tester"
    assert parsed["url"] == "https://www.upwork.com/jobs/Mobile-QA_~0123/"
    assert "Hourly" in parsed["budget"]
    assert parsed["posted"] == "Posted 2 days ago"
    assert "Report bugs" in parsed["description"]


def test_freelancer_normalizer():
    project = {
        "id": 1,
        "title": "Test Android app and report bugs",
        "seo_url": "android/Test-Android-App",
        "preview_description": "<p>Need a real device test.</p>",
        "submitdate": 1797130386,
        "type": "fixed",
        "currency": {"sign": "$"},
        "budget": {"minimum": 30, "maximum": 250},
    }
    normalized = normalize_freelancer(project)
    assert normalized["url"].startswith("https://www.freelancer.com/projects/")
    assert normalized["budget"] == "$30 - $250"
    assert "<p>" not in normalized["description"]


def test_opportunity_scoring_requires_testing_signal():
    assert score_opportunity("Modify Android Mobile Application") == (0, [])
    assert score_opportunity("Head of Design Growth") == (0, [])
    assert score_opportunity("Test Chess King on Android – Report Bugs")[0] > 0
    assert score_opportunity("Mobile App QA Tester")[0] > 0


def test_clean_job_url_strips_tracking_query():
    assert (
        clean_job_url("https://www.upwork.com/jobs/x_~1/?referrer=abc")
        == "https://www.upwork.com/jobs/x_~1/"
    )
    assert (
        upwork_job_id("https://www.upwork.com/jobs/a_~123/?ref=1")
        == upwork_job_id("https://www.upwork.com/jobs/b_~123/")
    )


def test_termux_script_contains_command_and_status():
    script = render_script("echo halo", "/sdcard/out.txt", "/sdcard/status.txt")
    assert "echo halo" in script
    assert "/sdcard/out.txt" in script
    assert "echo $?" in script


def test_zip_roundtrip(tmp_path):
    target = create_zip({"a.txt": "alpha", "sub/b.txt": "beta"}, tmp_path / "x.zip")
    with zipfile.ZipFile(target) as archive:
        assert archive.read("a.txt") == b"alpha"
        assert archive.read("sub/b.txt") == b"beta"
