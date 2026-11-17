<div align="center">

# SARSim-Agent

### A Task-Driven and Quality-Assured Agent Framework for SAR Data Simulation and Generation

[![CI](https://github.com/wxt117/SARSim-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/wxt117/SARSim-Agent/actions/workflows/ci.yml)
[![Python 3.10-3.12](https://img.shields.io/badge/Python-3.10--3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2EA44F.svg)](LICENSE)

**Xuanting Wu<sup>1</sup>, Fan Zhang<sup>1</sup>, Fei Ma<sup>1</sup>, Ling Guan<sup>2</sup>, Guochun Ma<sup>1</sup>, Deliang Xiang<sup>1</sup>, Yongsheng Zhou<sup>1</sup>**

<sup>1</sup> College of Information Science and Technology, Beijing University of Chemical Technology<br>
<sup>2</sup> National Key Laboratory of Scattering and Radiation

[Framework](#framework) | [Installation](#installation) | [Quickstart](#quickstart) | [Citation](#citation)

</div>

SARSim-Agent is the open-source framework accompanying our paper on task-driven SAR data simulation, generation, and augmentation. It connects heterogeneous SAR datasets and user requests to validated, executable workflows, then records the evidence produced by execution and evaluation.

<p align="center">
  <img src="docs/assets/sarsim-agent-workflow.png" width="100%" alt="SARSim-Agent workflow for 3D-guided full-azimuth B747 SAR generation">
</p>
<p align="center"><sub>Paper Fig. 2. An end-to-end workflow from dataset profiling and skill planning to verification, reporting, and bounded repair.</sub></p>

## Framework

SARSim-Agent treats SAR augmentation as a data-conditioned decision and execution problem, not as a single image-generation operation. The paper organizes the framework into six components:

1. **Problem formulation and system overview** map a SAR dataset, user request, execution constraints, skill library, and policy memory to an augmented dataset, executable recipe, and evidence reports.
2. **Schema-grounded profiling** scans files, images, labels, and metadata. Dataset-format hints or LLM proposals are compiled into a schema and checked before the schema is used.
3. **Benefit-aware hybrid planning** considers the request, dataset profile, available skills, resource constraints, expected benefit, cost, risk, and prior run evidence. Deterministic guardrails verify plan feasibility.
4. **Recipe-centric execution** compiles an accepted plan into a directed acyclic graph (DAG) of skill operations, input artifacts, parameters, dependencies, and expected outputs.
5. **Observer-driven evaluation and bounded repair** record checks for format consistency, image quality, SAR artifacts, distribution, duplicates, leakage, and optional downstream task performance. Repair responds to explicit observer failures with a limited set of permitted updates.
6. **Policy memory and evidence accumulation** record profiles, recipes, outcomes, and evaluation evidence to inform later planning.

The LLM-assisted layer proposes interpretations and plans. Dataset facts, schema acceptance, skill compatibility, and execution are governed by validators and runtime rules. The framework also distinguishes image-generation success from dataset-level evidence and measured downstream improvement; only a downstream evaluator supports a downstream performance claim.

<p align="center">
  <img src="docs/assets/sarsim-agent-architecture.png" width="100%" alt="SARSim-Agent framework architecture">
</p>
<p align="center"><sub>Paper Fig. 4. LLM-assisted proposals are separated from the deterministic framework core; verification and memory provide bounded feedback.</sub></p>

## Installation

Python 3.10-3.12 is supported. The environment file installs the project into the Conda environment named `local`:

```bash
git clone https://github.com/wxt117/SARSim-Agent.git
cd SARSim-Agent
conda env create -n local -f environment.yml
conda activate local
sarsim-agent --help
```

For development and tests:

```bash
conda run -n local python -m pip install -e ".[dev]"
conda run -n local python -m pytest
```

## Quickstart

The included CPU demo creates a small SAR-like dataset, profiles its layout, applies deterministic augmentation, and evaluates the outputs. Run these commands from the repository root with `local` activated:

```bash
conda run -n local python examples/make_demo_dataset.py --output outputs/quickstart/dataset

sarsim-agent profile-dataset \
  --root outputs/quickstart/dataset \
  --request "augment the vehicle SAR chips while preserving polarization metadata" \
  --output outputs/quickstart/profile

sarsim-agent bridge-format \
  --profile outputs/quickstart/profile \
  --output outputs/quickstart/profile

sarsim-agent traditional-augment \
  --dataset outputs/quickstart/dataset \
  --output outputs/quickstart/augmentation \
  --target-count 12 \
  --run

sarsim-agent evaluate-output \
  --input outputs/quickstart/augmentation/generated_images \
  --output outputs/quickstart/evaluation \
  --expected-count 12
```

To inspect a natural-language plan and recipe, `agent-run` defaults to dry-run:

```bash
sarsim-agent agent-run \
  --request "use traditional SAR augmentation on outputs/quickstart/dataset and generate 12 samples" \
  --dataset-root outputs/quickstart/dataset \
  --output outputs/quickstart/agent \
  --no-memory
```

Optional LLM intent parsing and planning can be enabled with the configurations in [`configs/llm/`](configs/llm/). The deterministic workflow does not require an LLM.

## Repository

```text
saga/       framework implementation, skills, observers, and command-line interface
configs/    dataset formats, planning policies, and skill settings
examples/   self-contained demonstration dataset generator
tests/      unit and integration tests
docs/       architecture, runtime, protocol, and skill documentation
```

The Python module retains the import path `saga`; the installed command is `sarsim-agent`.

See the [architecture](docs/architecture.md), [runtime](docs/agent_runtime.md), [skill catalog](docs/skill_catalog.md), and [protocol](docs/protocol.md) for the framework design, execution interfaces, and data contracts.

## Citation

```bibtex
@misc{wu2026sarsimagent,
  title  = {SARSim-Agent: A Task-Driven and Quality-Assured Agent Framework for SAR Data Simulation and Generation},
  author = {Wu, Xuanting and Zhang, Fan and Ma, Fei and Guan, Ling and Ma, Guochun and Xiang, Deliang and Zhou, Yongsheng},
  year   = {2026},
  note   = {Research manuscript},
  url    = {https://github.com/wxt117/SARSim-Agent}
}
```

Machine-readable citation metadata are available in [`CITATION.cff`](CITATION.cff).

## License

SARSim-Agent is released under the [MIT License](LICENSE).
