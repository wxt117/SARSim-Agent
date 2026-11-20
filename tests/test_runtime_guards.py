from __future__ import annotations

from unittest.mock import patch

import pytest
import yaml

from saga.agent.recipe_generator import generate_classification_evaluation_recipe, maybe_append_classification_evaluation_step
from saga.core.config import save_json
from saga.core.recipe import RecipeStep, SagaRecipe
from saga.executor.recipe_executor import execute_recipe, topological_steps
from saga.memory.policy_bank import build_memory_entry, extract_classification_outcome
from saga.observer.parameter_repair import build_parameter_repair_plan


def test_generation_always_attaches_one_duplicate_check(tmp_path):
    steps = [RecipeStep(id="export_dataset", skill="ExportDatasetSkill")]
    args = dict(steps=steps, baseline_dataset="dataset", augmented_from_step="export_dataset", output_dir=tmp_path)
    maybe_append_classification_evaluation_step(intent={}, **args)
    assert [step.skill for step in steps] == ["ExportDatasetSkill", "DuplicateNearDuplicateSkill"]
    maybe_append_classification_evaluation_step(intent={"goals": ["downstream_benefit_validation"]}, **args)
    assert len({step.id for step in steps}) == len(steps)
    assert steps[-1].depends_on == ["leakage_check", "duplicate_check"]
    topological_steps(steps)


def test_standalone_evaluation_attaches_required_quality_gate(tmp_path):
    recipe = generate_classification_evaluation_recipe(
        request_text="compare classification performance", intent_spec={"intent": {"baseline_dataset": "baseline", "augmented_dataset": "augmented"}},
        dataset_profile_path=None, validated_profile={}, bridge_report={}, output_dir=tmp_path,
    )
    by_id = {step.id: step for step in recipe.pipeline}
    assert by_id["evaluate_outputs"].skill == "QualityEvaluationSkill"
    assert "evaluate_outputs" in by_id["evaluate_classification"].depends_on
    topological_steps(recipe.pipeline)


def test_duplicate_step_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        topological_steps([RecipeStep(id="same", skill="one"), RecipeStep(id="same", skill="two")])


def test_failed_dependency_never_launches_following_skill(tmp_path):
    recipe = SagaRecipe(
        "guard",
        "test",
        pipeline=[
            RecipeStep(id="first", skill="FirstSkill"),
            RecipeStep(id="second", skill="SecondSkill", depends_on=["first"]),
        ],
    )
    recipe_path = tmp_path / "recipe.yaml"
    recipe_path.write_text(yaml.safe_dump(recipe.to_dict()))
    with patch(
        "saga.executor.recipe_executor.execute_step",
        return_value={"step_id": "first", "skill": "FirstSkill", "status": "failed"},
    ) as execute:
        report = execute_recipe(recipe_path, tmp_path / "run", stop_on_error=False)
    assert execute.call_count == 1
    assert report["status"] == "failed"
    assert report["steps"][1]["status"] == "failed"


def test_repair_stops_at_trial_limit_and_preserves_recipe(tmp_path):
    recipe = SagaRecipe(
        "repair",
        "traditional_augmentation",
        pipeline=[
            RecipeStep(
                id="augment",
                skill="TraditionalAugmentationSkill",
                params={"skill_overrides": {"blur_probability": 0.08}},
            ),
        ],
    )
    original = recipe.to_dict()
    evaluation = {"triggers": [{"name": "flat_outputs"}]}
    plan = build_parameter_repair_plan(recipe, evaluation, output_dir=tmp_path / "allowed", max_trials=1, trial_index=0)
    assert plan["status"] == "planned"
    assert plan["patch_count"] > 0
    assert recipe.to_dict() == original
    blocked = build_parameter_repair_plan(
        recipe, evaluation, output_dir=tmp_path / "blocked", max_trials=1, trial_index=1
    )
    assert blocked["status"] == "blocked"
    assert blocked["patch_count"] == 0
    assert not (tmp_path / "blocked" / "revised_recipe.yaml").exists()


def test_memory_does_not_treat_dry_run_scores_as_measured():
    outcome = extract_classification_outcome(
        {}, {}, {"status": "dry_run", "dry_run": True, "baseline": 0.6, "augmented": 0.9, "verdict": "improved"}
    )
    assert not outcome["available"]
    assert outcome["verdict"] is None


def test_memory_respects_evidence_rejection(tmp_path):
    save_json(
        tmp_path / "execution" / "recipe_execution.json",
        {
            "status": "succeeded",
            "dry_run": False,
            "steps": [
                {
                    "step_id": "evaluate_classification",
                    "skill": "ClassificationEvaluationSkill",
                    "evaluator_report": {"status": "succeeded", "dry_run": False, "baseline": 0.6, "augmented": 0.9},
                }
            ],
        },
    )
    save_json(tmp_path / "benefit_evidence.json", {"evidence_level": 1, "downstream_claim_allowed": False})
    entry = build_memory_entry(tmp_path)
    outcome = entry["outcomes"]["classification"]
    assert not outcome["available"]
    assert outcome["verdict"] == "unqualified_task_improvement"
