# SARSim-Agent Architecture

SARSim-Agent is a framework for selecting, executing, and evaluating SAR simulation and augmentation workflows. It combines flexible semantic proposals with deterministic data validation, guarded planning, and auditable execution.

## Problem Formulation and System Overview

Given dataset `D`, request `q`, resource constraints `C`, skill library `K`, and policy memory `M`, SARSim-Agent produces an augmented dataset, executable recipe DAG, and evidence reports:

```text
SARSim-Agent(D, q, C, K, M) -> (D_aug, recipe, evidence)
```

## Workflow

```text
SAR dataset + natural-language request + resource constraints
  -> raw dataset profile
  -> candidate schema and validated dataset description
  -> intent and skill planning with feasibility guardrails
  -> executable recipe DAG
  -> skill execution and standardized reports
  -> observer evidence and optional bounded repair
  -> exported dataset and run record
```

## Components

### Dataset profiling and schema grounding

The profiler records observable facts without assigning meaning to ambiguous path or filename tokens. Format parsers, user hints, or optional LLM assistance can propose a `DatasetFormatSpec`; deterministic validation checks that its rules parse the data and satisfy required fields before the schema is used for filtering or execution.

Implementation: `saga/data/profile.py`, `saga/data/format_bridge.py`, and `saga/data/format_validation.py`.

### Hybrid planning

Intent recognition and planning use the request, validated dataset profile, resource constraints, skill capabilities, and relevant policy memory. Optional LLM output is treated as a proposal. Skill compatibility rules and plan verification decide whether a proposal is feasible; the planner ranks candidates using benefit, cost, risk, and prior evidence.

Implementation: `saga/agent/intent_recognizer.py`, `saga/agent/planner.py`, `saga/agent/plan_verifier.py`, and `saga/agent/plan_ranker.py`.

### Recipe execution

An accepted plan is compiled into a `SagaRecipe` DAG. Nodes declare operations, inputs, parameters, dependencies, and expected outputs. The executor runs available skills through a common interface and records status, artifacts, warnings, and provenance in structured reports. Dry-run planning and real execution use the same recipe representation.

Implementation: `saga/core/recipe.py`, `saga/core/protocol.py`, and `saga/executor/recipe_executor.py`.

### Observers, repair, and evidence

Observers check output consistency, basic image quality, SAR-specific artifacts, distribution, duplicates, leakage, and optional downstream task metrics. The framework keeps generation status separate from evidence about dataset utility. Repair is triggered by explicit observer findings and constrained to supported changes and a bounded number of attempts.

Implementation: `saga/observer/`, `saga/agent/auto_repair.py`, `saga/agent/benefit_evidence.py`, and `saga/exporter/`.

### Policy memory

Run records can capture validated profiles, intents, recipes, outcomes, and observer evidence. Similar records may inform future planning, subject to the same schema and skill guardrails as a new request.

Implementation: `saga/memory/policy_bank.py`.

## Design Boundaries

- LLMs can propose semantic interpretations and plans; validators decide whether they are usable.
- Skills expose declared inputs, parameters, outputs, and execution reports.
- A serialized recipe is the boundary between planning and execution.
- Lightweight observers provide quality and consistency evidence; downstream improvement requires a downstream evaluator.
- Memory provides planning evidence and does not bypass validation or execution checks.

## Command-Line Interface

The installed command is `sarsim-agent`. The Python module remains `saga` for compatibility with the implementation package.

```bash
sarsim-agent --help
sarsim-agent profile-dataset --help
sarsim-agent agent-run --help
```

See the [protocol](protocol.md) for data contracts and recipe structures.
