from __future__ import annotations

import copy

import pytest

from saga.agent.benefit_evidence import build_benefit_evidence_report


def execution_report() -> dict:
    return {
        "status": "succeeded",
        "dry_run": False,
        "steps": [
            {"step_id": "run", "skill": "TraditionalAugmentationSkill", "status": "succeeded", "image_count": 2},
            {"step_id": "evaluate_outputs", "status": "passed", "quality_report": {"status": "passed", "triggers": []}},
        ],
    }


def evidence(tmp_path, execution):
    return build_benefit_evidence_report(tmp_path, execution_report=execution)


def add_classifier(execution, *, baseline=0.6, augmented=0.7, **overrides):
    report = {"status": "succeeded", "dry_run": False, "baseline": baseline, "augmented": augmented, **overrides}
    execution["steps"].append(
        {"skill": "ClassificationEvaluationSkill", "status": "succeeded", "evaluator_report": report}
    )


def add_data_gates(execution):
    execution["steps"].extend([
        {"skill": "DuplicateNearDuplicateSkill", "status": "passed", "duplicate_report": {"status": "passed", "pair_count": 0}},
        {"skill": "LeakageCheckSkill", "status": "passed", "leakage_report": {"status": "passed", "trigger_count": 0}},
    ])


def test_generation_and_manifest_do_not_establish_quality_or_coverage(tmp_path):
    execution = execution_report()
    execution["steps"] = [
        execution["steps"][0],
        {"step_id": "export_dataset", "status": "succeeded", "manifest_count": 2},
    ]
    result = evidence(tmp_path, execution)
    assert result["evidence_level"] == 1
    assert not result["lightweight_claim_allowed"]


def test_passed_quality_establishes_level_two(tmp_path):
    assert evidence(tmp_path, execution_report())["evidence_level"] == 2


def test_passed_artifact_probe_establishes_level_three(tmp_path):
    execution = execution_report()
    execution["steps"].append({"step_id": "evaluate_sar_artifacts", "status": "passed", "triggers": []})
    execution["steps"].append({"step_id": "export_dataset", "status": "succeeded", "manifest_count": 2})
    result = evidence(tmp_path, execution)
    assert result["evidence_level"] == 3
    assert not result["downstream_claim_allowed"]


@pytest.mark.parametrize("status", ["failed", "blocked", "dry_run", "unavailable"])
def test_unverified_quality_does_not_upgrade_evidence(tmp_path, status):
    execution = execution_report()
    execution["steps"][1]["quality_report"]["status"] = status
    assert evidence(tmp_path, execution)["evidence_level"] == 1


@pytest.mark.parametrize("baseline,augmented", [(0.0, 0.1), (0.6, 0.7)])
def test_measured_improvement_establishes_level_five(tmp_path, baseline, augmented):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution, baseline=baseline, augmented=augmented)
    result = evidence(tmp_path, execution)
    assert result["evidence_level"] == 5
    assert result["downstream_claim_allowed"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "failed"},
        {"dry_run": True},
        {"baseline": float("nan")},
        {"augmented": float("inf")},
        {"leakage_risk": "high"},
        {"augmented": 0.6, "verdict": "improved"},
        {"augmented": 0.5, "verdict": "improved"},
    ],
)
def test_invalid_or_non_improving_evaluator_never_supports_gain(tmp_path, overrides):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution, **overrides)
    result = evidence(tmp_path, execution)
    assert result["evidence_level"] < 5
    assert not result["downstream_claim_allowed"]


@pytest.mark.parametrize("gate", ["quality", "leakage", "duplicates"])
def test_failed_data_gate_invalidates_task_gain(tmp_path, gate):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution)
    if gate == "quality":
        execution["steps"][1]["quality_report"]["triggers"] = [{"type": "count_mismatch"}]
    elif gate == "leakage":
        execution["steps"][3]["leakage_report"]["trigger_count"] = 1
    else:
        execution["steps"][2]["duplicate_report"]["pair_count"] = 1
    assert not evidence(tmp_path, execution)["downstream_claim_allowed"]


def test_dry_run_cannot_reuse_measured_results(tmp_path):
    execution = execution_report()
    add_classifier(execution)
    execution["dry_run"] = True
    before = copy.deepcopy(execution)
    result = evidence(tmp_path, execution)
    assert result["evidence_level"] == 1
    assert not result["downstream_claim_allowed"]
    assert execution == before


@pytest.mark.parametrize("skill", [None, "QualityEvaluationSkill", "DuplicateNearDuplicateSkill", "LeakageCheckSkill"])
def test_missing_required_observers_never_qualify_downstream_gain(tmp_path, skill):
    execution = execution_report()
    execution["steps"][1]["skill"] = "QualityEvaluationSkill"
    add_data_gates(execution)
    add_classifier(execution)
    execution["steps"] = [
        step for step in execution["steps"]
        if (skill is not None and step.get("skill") != skill)
        or (skill is None and step.get("skill") == "ClassificationEvaluationSkill")
    ]
    result = evidence(tmp_path, execution)
    assert not result["downstream_claim_allowed"]
    assert any("unverified gates" in reason for reason in result["level_reasons"])


@pytest.mark.parametrize("gate", [1, 2, 3])
@pytest.mark.parametrize("override", [{"dry_run": True}, {"status": "failed"}, {"status": "blocked"}])
def test_stale_passed_report_cannot_override_unverified_observer_step(tmp_path, gate, override):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution)
    execution["steps"][gate].update(override)
    assert not evidence(tmp_path, execution)["downstream_claim_allowed"]


@pytest.mark.parametrize("report_key", ["quality_report", "duplicate_report", "leakage_report"])
def test_observer_report_dry_run_never_qualifies_task_gain(tmp_path, report_key):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution)
    next(step[report_key] for step in execution["steps"] if report_key in step)["dry_run"] = True
    assert not evidence(tmp_path, execution)["downstream_claim_allowed"]


@pytest.mark.parametrize("override", [{"status": "failed"}, {"status": "blocked"}, {"dry_run": True}])
def test_unverified_classifier_step_cannot_reuse_successful_report(tmp_path, override):
    execution = execution_report()
    add_data_gates(execution)
    add_classifier(execution)
    execution["steps"][-1].update(override)
    assert not evidence(tmp_path, execution)["downstream_claim_allowed"]


def test_custom_quality_step_id_is_recognized_by_skill(tmp_path):
    execution = execution_report()
    execution["steps"][1].update(step_id="screen_samples", skill="QualityEvaluationSkill")
    add_data_gates(execution)
    add_classifier(execution)
    assert evidence(tmp_path, execution)["downstream_claim_allowed"]
