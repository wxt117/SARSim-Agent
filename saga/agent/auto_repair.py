from __future__ import annotations

from pathlib import Path
from typing import Any

from saga.agent.benefit_evidence import build_benefit_evidence_report, observer_passed
from saga.core.config import load_mapping, save_json, save_text
from saga.core.recipe import SagaRecipe
from saga.executor.recipe_executor import execute_recipe
from saga.observer.parameter_repair import build_parameter_repair_plan


AUTO_REPAIR_VERSION = "saga_bounded_auto_repair_v1"


def run_bounded_auto_repair(
    run_dir: str | Path,
    output_dir: str | Path | None = None,
    max_trials: int = 3,
    trial_index: int = 0,
    execute_revised: bool = False,
    dry_run: bool = True,
    continue_on_error: bool = True,
) -> dict[str, Any]:
    run_path = Path(run_dir).expanduser().resolve()
    out = Path(output_dir).expanduser().resolve() if output_dir else run_path / "auto_repair"
    out.mkdir(parents=True, exist_ok=True)
    recipe_path = run_path / "recipe.yaml"
    execution_path = run_path / "execution" / "recipe_execution.json"
    if not recipe_path.exists():
        raise FileNotFoundError(f"Missing recipe: {recipe_path}")
    recipe = SagaRecipe.from_path(recipe_path)
    execution = load_optional_mapping(execution_path)
    before_evidence = build_benefit_evidence_report(run_dir=run_path, output_dir=out / "before", execution_report=execution)
    repair_plan = build_parameter_repair_plan(
        recipe=recipe,
        evaluation=None,
        output_dir=out / "parameter_repair",
        max_trials=max_trials,
        trial_index=trial_index,
        dry_run=False,
        execution_report=execution,
    )
    revised_recipe = (repair_plan.get("artifacts") or {}).get("revised_recipe_yaml")
    should_execute = bool(execute_revised and revised_recipe and repair_plan.get("status") in {"planned", "dry_run"})
    revised_execution = None
    after_evidence = None
    if should_execute:
        revised_execution = execute_recipe(
            recipe_path=revised_recipe,
            output_dir=out / "revised_execution",
            dry_run=dry_run,
            stop_on_error=not continue_on_error,
        )
        candidate_state = {
            "request": (load_optional_mapping(run_path / "agent_state.json") or {}).get("request"),
            "task": revised_execution.get("task"),
            "dry_run": dry_run,
            "execution_status": revised_execution.get("status"),
        }
        save_json(out / "agent_state.json", candidate_state)
        save_text(out / "recipe.yaml", Path(revised_recipe).read_text(encoding="utf-8"))
        after_evidence = build_benefit_evidence_report(
            run_dir=out,
            output_dir=out / "after",
            execution_report=revised_execution,
            state=candidate_state,
        )
    status = repair_status(repair_plan=repair_plan, revised_execution=revised_execution, execute_revised=execute_revised)
    acceptance = assess_repair(before_evidence, after_evidence, revised_execution)
    report = {
        "schema_version": AUTO_REPAIR_VERSION,
        "status": status,
        "source_run_dir": run_path.as_posix(),
        "output_dir": out.as_posix(),
        "bounded": True,
        "max_trials": int(max_trials),
        "trial_index": int(trial_index),
        "execute_revised": bool(execute_revised),
        "dry_run": bool(dry_run),
        "before_evidence": summarize_evidence(before_evidence),
        "repair_plan": {
            "status": repair_plan.get("status"),
            "patch_count": repair_plan.get("patch_count"),
            "revised_recipe_yaml": revised_recipe,
            "trigger_count": repair_plan.get("trigger_count"),
        },
        "revised_execution": {
            "status": revised_execution.get("status") if revised_execution else None,
            "report_path": (out / "revised_execution" / "recipe_execution.json").as_posix() if revised_execution else None,
        },
        "after_evidence": summarize_evidence(after_evidence or {}),
        "accepted": acceptance["accepted"],
        "acceptance": acceptance,
        "notes": [
            "Auto repair is bounded and whitelist-based; it mutates only parameters allowed by ParameterRepairPlan.",
            "By default this command writes repair artifacts without real expensive reruns.",
            "Acceptance requires real execution, passed observer checks, and resolved observer failures or a higher evidence level.",
        ],
    }
    save_json(out / "auto_repair_report.json", report)
    save_text(out / "auto_repair_report.md", render_auto_repair_markdown(report))
    return report


def repair_status(
    *,
    repair_plan: dict[str, Any],
    revised_execution: dict[str, Any] | None,
    execute_revised: bool,
) -> str:
    if repair_plan.get("status") in {"blocked", "unsupported"}:
        return str(repair_plan.get("status"))
    if not repair_plan.get("patch_count"):
        return "not_needed"
    if not execute_revised:
        return "planned"
    if revised_execution is None:
        return "planned_not_executed"
    if revised_execution.get("status") not in {"succeeded", "warning", "dry_run"}:
        return "revised_failed"
    if revised_execution.get("dry_run") or revised_execution.get("status") == "dry_run":
        return "revised_dry_run"
    return "revised_executed"


def accept_repair(
    before: dict[str, Any],
    after: dict[str, Any] | None,
    execution: dict[str, Any] | None,
) -> bool:
    return assess_repair(before, after, execution)["accepted"]


def assess_repair(
    before: dict[str, Any],
    after: dict[str, Any] | None,
    execution: dict[str, Any] | None,
) -> dict[str, Any]:
    def decision(accepted: bool, reason: str) -> dict[str, Any]:
        return {"accepted": accepted, "reason": reason}

    if not after or not execution:
        return decision(False, "No revised execution and evidence are available.")
    if execution.get("dry_run") is not False or execution.get("status") not in {"succeeded", "warning"}:
        return decision(False, "Repair acceptance requires successful real execution.")
    if not execution.get("steps"):
        return decision(False, "No revised step execution reports are available.")
    if any(step.get("dry_run") or step.get("status") not in {"succeeded", "passed", "warning"} for step in execution.get("steps") or []):
        return decision(False, "A revised execution step is unverified or unsuccessful.")
    before_level = int(before.get("evidence_level") or 0)
    after_level = int(after.get("evidence_level") or 0)
    if after_level < max(2, before_level):
        return decision(False, "Revised evidence is insufficient or regresses.")
    before_probes = before.get("summaries") or {}
    after_probes = after.get("summaries") or {}
    if not observer_passed(after_probes.get("quality") or {}):
        return decision(False, "The revised output quality check has not passed.")
    resolved_failure = False
    for name in ("quality", "sar_artifacts", "distribution", "duplicates", "leakage"):
        previous = before_probes.get(name) or {}
        current = after_probes.get(name) or {}
        if previous.get("available") or current.get("available"):
            if not observer_passed(current):
                return decision(False, f"The {name} check is missing, unverified, or still failing.")
            if int(previous.get("trigger_count") or 0) > 0 or int(previous.get("pair_count") or 0) > 0:
                resolved_failure = True
    if not resolved_failure and after_level <= before_level:
        return decision(False, "No observer failure was resolved and the evidence level did not improve.")
    return decision(True, "Real execution passed observer checks and resolved failures or improved evidence.")


def summarize_evidence(report: dict[str, Any]) -> dict[str, Any]:
    if not report:
        return {}
    return {
        "evidence_level": report.get("evidence_level"),
        "evidence_label": report.get("evidence_label"),
        "downstream_claim_allowed": report.get("downstream_claim_allowed"),
        "recommended_next_action": report.get("recommended_next_action"),
    }


def render_auto_repair_markdown(report: dict[str, Any]) -> str:
    repair = report.get("repair_plan") or {}
    lines = [
        "# SARSim-Agent Bounded Auto Repair",
        "",
        f"- Status: `{report.get('status')}`",
        f"- Source run: `{report.get('source_run_dir')}`",
        f"- Trial: {report.get('trial_index')} / {report.get('max_trials')}",
        f"- Patch count: {repair.get('patch_count')}",
        f"- Revised recipe: `{repair.get('revised_recipe_yaml')}`",
        f"- Execute revised: `{report.get('execute_revised')}`",
        f"- Revised execution: `{(report.get('revised_execution') or {}).get('status')}`",
        f"- Accepted: `{report.get('accepted')}`",
        f"- Acceptance reason: {(report.get('acceptance') or {}).get('reason')}",
        "",
        "## Evidence",
        "",
        f"- Before: `{report.get('before_evidence')}`",
        f"- After: `{report.get('after_evidence')}`",
        "",
    ]
    return "\n".join(lines)


def load_optional_mapping(path: str | Path) -> dict[str, Any]:
    value = Path(path)
    if not value.exists():
        return {}
    return load_mapping(value)
