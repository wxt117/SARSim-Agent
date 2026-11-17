# SARSim-Agent Diffusion LoRA Skill

`DiffusionLoRAGenerationSkill` adapts text-caption LoRA training and inference to the framework's recipe and reporting interfaces. Geometry-conditioned generation uses the separate `GeoDiffSARSkill`.

## Inputs and configuration

Use paired image/`.txt` captions, or images with a validated dataset configuration from which captions can be staged. Configure the trainer and inference paths in [diffusion_lora.yaml](../configs/skills/diffusion_lora.yaml).

| Setting | Purpose |
| --- | --- |
| `adapter.project_root` | Trainer checkout |
| `adapter.conda_env` | Execution environment; defaults to `local` |
| `adapter.default_model_family` | `flux`, `sd3`, or `sdxl` |
| `adapter.pretrained_models` | Base checkpoint for each model family |
| `adapter.train_scripts`, `adapter.inference_scripts` | Backend entry points |
| `adapter.clip_l`, `adapter.clip_g`, `adapter.t5xxl`, `adapter.ae` | Model-family encoder and autoencoder paths |
| `target_count`, `max_train_samples`, `stage_balance_fields` | Output count and training sample selection |

Dataset semantics come from validated metadata. Missing captions do not authorize guessing physical attributes.

## Plan and execute

Inspect command construction first:

```bash
conda run -n local sarsim-agent diffusion-lora \
  --dataset /path/to/captioned-dataset \
  --output outputs/lora-plan \
  --config configs/skills/diffusion_lora.yaml \
  --model-family flux \
  --target-count 12 \
  --dry-run
```

Add `--run` to execute with the configured backend. Run reports record the effective parameters, commands, statuses, and artifact paths. Training and inference remain subject to the selected backend's numerical behavior and seed settings.

A natural-language request can route through the framework:

```bash
conda run -n local sarsim-agent agent-run \
  --request "train a LoRA model on the captioned SAR dataset and generate 12 samples" \
  --dataset-root /path/to/captioned-dataset \
  --output outputs/lora-agent \
  --diffusion-lora-config configs/skills/diffusion_lora.yaml
```

This command defaults to dry-run. The resulting recipe attaches observers and records the generated-data evidence when executed.

## Bounded repair

Observer triggers can produce a parameter repair plan for supported parameters such as training epochs, training sample count, inference steps, guidance, and LoRA multiplier. [parameter_repair.py](../saga/observer/parameter_repair.py) defines the bounds.

A revised recipe is recorded as an artifact; executing it is a separate runtime action. Generation success and lightweight probes do not establish downstream task improvement.
