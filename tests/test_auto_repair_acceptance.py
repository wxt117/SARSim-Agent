from __future__ import annotations

import copy

import pytest

from saga.agent.auto_repair import accept_repair, assess_repair, repair_status


def execution():
    return {"status": "succeeded", "dry_run": False, "steps": [{"status": "succeeded", "dry_run": False}]}


def evidence(level=3, triggers=0):
    return {
        "evidence_level": level,
        "summaries": {
            "quality": {"available": True, "status": "passed", "trigger_count": 0, "dry_run": False},
            "distribution": {"available": True, "status": "warning" if triggers else "passed", "trigger_count": triggers, "dry_run": False},
        },
    }


def test_dry_run_never_accepts_repair_even_with_higher_evidence():
    report = execution()
    report["dry_run"] = True
    assert not accept_repair(evidence(2), evidence(3), report)
    assert not accept_repair({"evidence_level": 1}, {"evidence_level": 1}, report)
    assert repair_status(repair_plan={"patch_count": 1}, revised_execution=report, execute_revised=True) == "revised_dry_run"


@pytest.mark.parametrize("status", ["failed", "blocked", "skipped", "dry_run", "running", None])
def test_unverified_execution_never_accepts_repair(status):
    report = execution()
    report["status"] = status
    assert not accept_repair(evidence(2), evidence(3), report)


def test_real_execution_with_no_improvement_is_not_accepted():
    assert not accept_repair(evidence(), evidence(), execution())


def test_resolved_observer_failure_accepts_repair_at_same_level():
    before, after, report = evidence(triggers=2), evidence(), execution()
    original = copy.deepcopy((before, after, report))
    assert accept_repair(before, after, report)
    assert (before, after, report) == original


def test_remaining_or_missing_checks_prevent_acceptance():
    before = evidence(triggers=2)
    assert not accept_repair(before, evidence(triggers=1), execution())
    after = evidence(4)
    del after["summaries"]["distribution"]
    assert not accept_repair(before, after, execution())


def test_failed_step_cannot_hide_under_successful_run_status():
    report = execution()
    report["steps"][0]["status"] = "blocked"
    assert not accept_repair(evidence(2), evidence(3), report)


def test_higher_measured_evidence_with_passed_checks_accepts_repair():
    decision = assess_repair(evidence(2), evidence(3), execution())
    assert decision["accepted"]
    assert decision["reason"]


def test_evidence_regression_and_missing_quality_prevent_acceptance():
    assert not accept_repair(evidence(4, triggers=2), evidence(3), execution())
    after = evidence(4)
    del after["summaries"]["quality"]
    assert not accept_repair(evidence(3), after, execution())
