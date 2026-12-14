"""Unit tests tanpa device: config, safety, income, workflow, memory."""
from __future__ import annotations

from pathlib import Path

import pytest

from modules.config import load_config
from modules.errors import WorkflowError, is_retryable
from modules.flow import render
from modules.income import score_lead
from modules.memory import Memory
from modules.runtime import normalize_selectors
from modules.safety import SafetyPolicy
from modules.workflow import load_workflow, plan_workflow, validate_workflow

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT / "config.yaml")


def test_config_has_required_sections():
    assert CFG["device"]["serial"]
    assert CFG["paths"]["workflows"] == "workflows"
    assert CFG["agent"]["db_path"].endswith(".db")
    assert CFG["planner"]["mode"] in {"rule", "llm"}


def test_safety_blocks_finance_and_sensitive_text():
    policy = SafetyPolicy(CFG)
    assert not policy.check_package("id.dana").allowed
    assert not policy.check_package("id.co.bankbkemobile.digitalbank").allowed
    assert not policy.check_text("Transfer sekarang").allowed
    assert not policy.check_text("Masukkan PIN").allowed
    assert policy.check_text("Buka Baterai").allowed
    assert not policy.check_action("uninstall").allowed
    assert policy.check_action("uninstall", {"_confirmed": True}).allowed


def test_income_scoring_precision():
    assert score_lead("QA Analyst - Sportsbook", ["testing"])[0] >= 15
    assert score_lead("Databricks QA Engineer", ["test"])[0] >= 15
    assert score_lead("Mobile Developer (Flutter)", ["flutter"])[0] >= 10
    # Tag soup RemoteOK tidak boleh lolos tanpa sinyal di judul.
    assert score_lead("Head of Design Growth", ["mobile", "android"]) == (0, [])
    assert score_lead("Shipping Receiving and Inventory Clerks", ["testing"]) == (0, [])
    assert score_lead("Technical Support Engineer", ["testing"]) == (0, [])


def test_workflow_plan_renders_variables():
    spec = load_workflow(CFG, "client_qa")
    plan = plan_workflow(spec, {"package": "app.mihon"})
    assert plan["workflow"] == "client_qa"
    assert len(plan["steps"]) == 11
    assert plan["steps"][1]["name"] == "Buka app.mihon"
    assert plan["steps"][1]["kind"] == "action"


def test_workflow_validation_rejects_ambiguous_step():
    with pytest.raises(WorkflowError):
        validate_workflow({"steps": [{"id": "x", "action": "home", "skill": "system.home"}]})
    with pytest.raises(WorkflowError):
        validate_workflow({"steps": []})


def test_render_unknown_variable():
    with pytest.raises(Exception):
        render("{{ missing }}", {})
    assert render("{{ app }}", {"app": "mihon"}) == "mihon"


def test_memory_lead_dedupe_and_score(tmp_path):
    memory = Memory(tmp_path / "test.db")
    try:
        assert memory.add_lead("remoteok", "QA Engineer", "https://x/1", score=12)
        assert not memory.add_lead("remoteok", "QA Engineer", "https://x/1", score=12)
        leads = memory.list_leads()
        assert len(leads) == 1
        assert leads[0]["score"] == 12
    finally:
        memory.close()


def test_runtime_selector_normalization():
    assert normalize_selectors("Baterai") == [{"text": "Baterai"}]
    assert normalize_selectors({"resource_id": "foo:id/bar"}) == [
        {"resource_id": "foo:id/bar"}
    ]
    with pytest.raises(Exception):
        normalize_selectors({"unknown": "x"})


def test_error_classification():
    assert is_retryable(RuntimeError("sementara"))
    assert not is_retryable(WorkflowError("invalid"))


def test_income_scan_does_not_require_device():
    import modules.skills.income  # noqa: F401
    import modules.skills.qa  # noqa: F401
    from modules.skills.base import get_skill

    assert get_skill("income.scan").requires_device is False
    assert get_skill("qa.smoke").requires_device is True
