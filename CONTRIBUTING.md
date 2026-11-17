# Contributing

SARSim-Agent is a research framework. Contributions should preserve deterministic behavior, explicit provenance, and the distinction between generated-data quality and downstream task benefit.

Before opening a pull request:

1. Create or update a focused test under `tests/`.
2. Run `conda run -n local python -m pytest`.
3. Run `conda run -n local ruff check .` and `conda run -n local python scripts/check_installation.py`.
4. Run `conda run -n local python scripts/check_publication.py`.
5. Do not add private datasets, model checkpoints, API keys, run directories, or third-party source trees to the repository.

For new skills, document inputs, outputs, controllable parameters, cost, failure modes, and the observer evidence required before claiming downstream benefit.
