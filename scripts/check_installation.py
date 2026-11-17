"""Build a wheel and exercise its resources and runtime outside the checkout."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALLED_CHECK = """
import sys
from pathlib import Path
prefix, dataset, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(prefix))
sys.prefix = str(prefix)
import saga
assert Path(saga.__file__).is_relative_to(prefix), saga.__file__
from saga.core.config import load_mapping, resolve_resource_path
from saga.agent.runtime import run_agent
config = resolve_resource_path('configs/saga.yaml')
assert config.is_file() and config.is_relative_to(prefix), config
assert load_mapping(config)['saga']['hardware']['preferred_conda_env'] == 'local'
for path in (prefix / 'share' / 'sarsim-agent' / 'configs').rglob('*.yaml'):
    assert isinstance(load_mapping(path), dict), path
state = run_agent(
    request=f'use traditional SAR augmentation on {dataset} and generate 4 samples',
    dataset_root=dataset, output_dir=output, memory_dir=output / 'memory',
    use_memory=False, dry_run=False,
)
assert state['execution_status'] in {'succeeded', 'warning'}, state
execution = load_mapping(state['execution_report_path'])
assert execution['skill_report_validation']['valid'], execution
export = next(step for step in execution['steps'] if step['step_id'] == 'export_dataset')
assert export['generated_image_count'] == 4, export
assert (Path(export['output_dir']) / 'manifest.jsonl').is_file(), export
assert any(step['skill'] == 'DuplicateNearDuplicateSkill' for step in execution['steps']), execution
assert not state['downstream_claim_allowed'], state
assert Path(state['memory_report_path']).is_file(), state
print('Installed wheel: packaged YAML and real CPU agent workflow passed.')
"""


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="sarsim-install-") as tmp:
        work = Path(tmp)
        wheels = work / "wheels"
        wheels.mkdir()
        run_captured(
            [
                sys.executable,
                "-c",
                "from setuptools.build_meta import build_wheel; import sys; build_wheel(sys.argv[1])",
                str(wheels),
            ],
            ROOT,
        )
        (wheel,) = wheels.glob("*.whl")
        prefix = work / "installed"
        run_captured([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(prefix), str(wheel)], work)
        dataset = work / "dataset"
        subprocess.run(
            [sys.executable, str(ROOT / "examples" / "make_demo_dataset.py"), "--output", str(dataset)],
            cwd=work,
            check=True,
            stdout=subprocess.PIPE,
        )
        subprocess.run(
            [sys.executable, "-I", "-c", INSTALLED_CHECK, str(prefix), str(dataset), str(work / "run")],
            cwd=work,
            check=True,
        )


def run_captured(command: list[str], cwd: Path) -> None:
    result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        result.check_returncode()


if __name__ == "__main__":
    main()
