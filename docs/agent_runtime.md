# SARSim-Agent Runtime

The runtime implements the paper's sequence: profile and validate the dataset, interpret the request, rank compatible skills, compile and verify a recipe, execute it, evaluate outputs, and record evidence and memory.

## Running a request

Run commands from the repository root in the `local` environment. The README [quickstart](../README.md#quickstart) creates a CPU demonstration dataset.

```bash
conda run -n local sarsim-agent agent-run \
  --request "use traditional SAR augmentation on outputs/quickstart/dataset and generate 12 samples" \
  --dataset-root outputs/quickstart/dataset \
  --output outputs/quickstart/agent \
  --no-memory
```

`agent-run` defaults to dry-run. Add `--run` to materialize the selected workflow. A real run is blocked when planner verification or the plan critic finds blocking issues.

For optional LLM assistance, supply credentials through the provider's environment variable and select a configuration from `configs/llm/`:

```bash
conda run -n local sarsim-agent agent-run \
  --request "profile the SAR dataset and propose an augmentation workflow" \
  --dataset-root /path/to/dataset \
  --output outputs/llm-plan \
  --llm-config configs/llm/deepseek_v4pro.yaml \
  --use-llm-intent \
  --use-llm-planner
```

LLM outputs are proposals. The deterministic framework validates dataset semantics, skill compatibility, and the compiled execution plan.

## Run artifacts

A run records profiles, candidate schema and validation results, intent and constraints, candidate plans and ranking, verification, the selected recipe, step execution reports, observer reports, benefit evidence, and the agent state. The main review points are:

| Artifact | Purpose |
| --- | --- |
| `recipe.yaml` | Selected steps, parameters, and dependencies |
| `plan_verification.json`, `plan_critic.json` | Feasibility and blocking findings |
| `execution/recipe_execution.json` | Actual step status and execution results |
| `benefit_evidence.json` | Evidence level, reasons, risks, downstream verdict |
| `agent_state.json`, `agent_run.md` | Run state and readable summary |

Paths to generated datasets and additional reports are recorded in the execution artifacts. A dry-run report is explicitly marked and does not establish successful generation or task improvement.

## Skills and backend configuration

Local transforms and observers execute in the framework. Model-based and simulation skills call the tools configured in `configs/skills/`, recording their commands and artifacts.

`DiffusionLoRAGenerationSkill` handles text-caption LoRA. The separate `GeoDiffSARSkill` composes geometry-condition extraction, ControlNet training or loading, geometric rendering, and inference. Gaussian splatting, style transfer, background generation, and RaySAR each have their own interface.

See the [skill catalog](skill_catalog.md) and [applicability matrix](skill_applicability_matrix.md). The registry distinguishes implemented execution interfaces from planned extensions.

## Evaluation and bounded repair

Observers check readability, count, intensity statistics, SAR artifacts, distribution, duplicates, and leakage when references are available. Classification evaluation runs only when requested. Only valid task evaluation showing improvement supports a downstream gain claim.

`RepairPolicySkill` records explicit triggers. Parameter repair can revise supported LoRA, style-transfer, and traditional-augmentation parameters within declared bounds. A repair plan does not itself rerun the model.

`auto-repair-run` can execute a revised recipe when explicitly requested. It respects the trial bound and compares the resulting evidence. Use the command help to inspect its execution options:

Repair acceptance requires real execution, passed quality and other recorded observer checks, and either resolution of the original observer failures or a higher evidence level. Checks recorded before repair must remain available afterward. Dry-run validation is reported as `revised_dry_run` with `accepted: false`; each acceptance decision includes a reason.

```bash
conda run -n local sarsim-agent repair-parameters --help
conda run -n local sarsim-agent auto-repair-run --help
conda run -n local sarsim-agent execute-recipe --help
```

The default framework configuration is `configs/saga.yaml`. LLM assistance is disabled by default, execution defaults to dry-run, and the repair budget defaults to three trials.

## Memory

Structured case memory records profiles, intents, recipes, execution outcomes, and evaluation evidence. Retrieval provides planning hints and does not override validation or feasibility checks. `--no-memory` disables retrieval for a request; memory recording follows the `memory.enabled` configuration.

The [protocol](protocol.md) describes the serialized data and reporting contracts.
