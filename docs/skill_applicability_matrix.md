# SARSim-Agent Skill Applicability

The planner combines dataset evidence, user intent, resource constraints, skill contracts, and prior run evidence. The table summarizes the main interfaces; [skill_registry.py](../saga/agent/skill_registry.py) and [benefit_estimator.py](../saga/agent/benefit_estimator.py) contain the executable declarations and planning priors.

| Skill | Required inputs | Suitable request | Checks |
| --- | --- | --- | --- |
| Traditional augmentation | Images and applicable labels/metadata | Fast sample expansion with conservative transforms | Quality, metadata preservation, duplicates |
| GAN generation | Training images or a configured generator | Learned appearance variation for target chips | Quality, diversity, artifacts |
| Diffusion LoRA | Images with captions or validated caption metadata | Metadata-conditioned generation | Quality, distribution, artifacts, duplicates |
| GeoDiff-SAR | Real SAR images, 3D prior, target geometry | Geometry-guided sparse-angle completion | Condition maps, angle metadata, artifacts |
| Gaussian splatting | Sparse views and azimuth metadata | Lightweight novel-view completion | View coverage, artifacts, duplicates |
| RaySAR and view sweeps | Compatible scene or 3D model and imaging geometry | Physics-based simulation | Geometry, output consistency, domain gap |
| Style transfer | Content images and style references | Cross-domain feature/style migration | Structure retention, artifacts, distribution |
| Background generation | Configured model and segmentation controls | Scene/background synthesis | Control consistency, quality |
| Target-background composition | Target and background banks; optional masks | Scene composition and image fusion | Mask, scale, label and image consistency |
| Classification evaluation | Baseline and augmented data with a controlled held-out split | Measure recognition performance | Split leakage, metric comparability |

Generation and simulation adapters use the paths in `configs/skills/`. An implemented adapter is an execution interface, not a guarantee that a backend is configured on a particular machine.

Object detection and segmentation evaluator entries are planned extension contracts. Requests requiring an unsupported evaluator must not be reported as successfully evaluated.

Lightweight observers provide data-quality evidence. Downstream improvement requires a real task evaluator result.
