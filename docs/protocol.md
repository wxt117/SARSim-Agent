# SARSim-Agent Protocol

The framework uses explicit data, recipe, execution, and evaluation contracts. The Python package and serialized schema identifiers retain the `saga` prefix for compatibility.

## Dataset contracts

`DatasetConfig` in [protocol.py](../saga/core/protocol.py) describes the dataset root, task, split directories, image and label options, and optional format specification.

`DatasetFormatSpec` in [format_spec.py](../saga/data/format_spec.py) describes parsing rules. Each rule has a name, regular expression, target (`relative_path`, `filename`, `stem`, or `parent`), named-group field mappings, and optional constants. Candidate rules must pass [format validation](../saga/data/format_validation.py) before the agent uses their semantics for execution.

`SagaSample` is the normalized sample representation:

```yaml
sample_id: train_sample_001
split: train
image:
  path: /path/to/dataset/sample.png
  width: 64
  height: 64
  domain: intensity
label:
  class_name: vehicle
  caption: "SAR image, vehicle"
  attributes: {}
metadata:
  polarization: hh
  azimuth_deg: 30
provenance:
  source: user
  synthetic: false
```

Unavailable semantic values remain `unknown`. A filename token alone does not establish its physical meaning.

## Recipe contract

[recipe.py](../saga/core/recipe.py) defines `SagaRecipe` and `RecipeStep`. A recipe contains:

| Field | Meaning |
| --- | --- |
| `schema_version` | `saga_recipe_v1` |
| `recipe_id`, `task`, `planner` | Run identity, task, and recipe generator |
| `inputs`, `filters` | Dataset and asset bindings, metadata selection |
| `pipeline` | Steps with `id`, `skill`, `params`, and `depends_on` |
| `metadata` | Request and planning provenance |

The executor orders steps by their declared dependencies and rejects cycles or missing dependencies. A recipe is the interface between planning and execution; an LLM proposal does not run a tool directly.

## Skill execution reports

[skill_report.py](../saga/core/skill_report.py) defines and validates `saga_skill_run_report_v1`. Each step records its identifier, skill, status, dry-run flag, elapsed time, inputs, outputs, metrics, artifacts, issues, warnings, observer triggers, and provenance.

The executor writes a run-level `recipe_execution.json`, progress checkpoints, and individual step reports. Planning, dry-run, warning, blocked, failed, and successful execution remain distinguishable in these artifacts.

## Evaluator and evidence reports

[evaluator_report.py](../saga/core/evaluator_report.py) records the downstream task, metric, baseline and augmented scores, delta, verdict, execution status, split policy, and artifacts. Dry-run preparation is not a measured task result.

[benefit_evidence.py](../saga/agent/benefit_evidence.py) aggregates execution and observer reports using the paper's evidence hierarchy:

| Level | Evidence |
| --- | --- |
| 1 | Planning, dry-run, failure, or insufficient verified output evidence |
| 2 | Generated samples with basic quality checks passed |
| 3 | Passed lightweight distribution, diversity, or artifact probes |
| 4 | Measured improvement in a dataset deficit, such as metadata coverage |
| 5 | Valid downstream evaluation showing task improvement |

Generating files or writing a manifest does not establish a dataset deficit improvement. Lower evidence levels do not support a downstream gain claim.

Lv5 requires a measured improvement and executed, passed quality, duplicate, and leakage checks. Missing checks and dry-run checks cannot qualify a result. Additional SAR artifact or distribution checks must also pass when present. Reports record which required checks remain unverified.

The classification adapter preserves explicit validation and test splits. When validation is missing, it derives validation from the training pool. Before preparing baseline and augmented branches, it rejects exact image content shared across different splits, including renamed copies and symlink aliases. Both branches use the same held-out samples, and training augmentation is excluded from validation and test.

## Export and memory

[dataset_exporter.py](../saga/exporter/dataset_exporter.py) writes images, a `manifest.jsonl`, dataset card, export report, and provenance. Manifest rows retain source paths, recipe identity, labels, metadata, and synthetic status.

[policy_bank.py](../saga/memory/policy_bank.py) stores structured run records and retrieves similar cases. Planning priors and memory suggestions remain subject to schema validation, skill compatibility, recipe verification, and observer checks.
