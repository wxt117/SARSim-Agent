from __future__ import annotations

import json

import pytest
import yaml
from PIL import Image

from saga.agent.benefit_evidence import build_benefit_evidence_report


@pytest.mark.parametrize("azimuth,expected_level", [(5, 3), (30, 4)])
def test_level_four_requires_observed_new_coverage(tmp_path, azimuth, expected_level):
    source = tmp_path / "source"
    source.mkdir()
    Image.new("L", (16, 16), 80).save(source / "sample.png")
    (source / "sample.txt").write_text("class: vehicle\nazimuth_deg: 0\npolarization: hh\n")
    config = tmp_path / "dataset.yaml"
    config.write_text(yaml.safe_dump({"dataset": {"name": "test", "root": str(source), "splits": {"train": "."}}}))
    (tmp_path / "recipe.yaml").write_text(
        yaml.safe_dump({"task": "traditional_augmentation", "inputs": {"dataset_config": str(config)}})
    )
    export = tmp_path / "export"
    export.mkdir()
    image = export / "generated.png"
    Image.new("L", (16, 16), 100).save(image)
    row = {
        "image": {"path": str(image)},
        "label": {"class_name": "vehicle"},
        "metadata": {"generated": True, "azimuth_deg": azimuth, "polarization": "hh"},
    }
    (export / "manifest.jsonl").write_text(json.dumps(row) + "\n")
    execution = {
        "status": "succeeded",
        "dry_run": False,
        "steps": [
            {"skill": "TraditionalAugmentationSkill", "image_count": 1},
            {"step_id": "evaluate_outputs", "status": "passed", "triggers": []},
            {"step_id": "evaluate_sar_artifacts", "status": "passed", "triggers": []},
            {"step_id": "export_dataset", "status": "succeeded", "generated_image_count": 1, "output_dir": str(export)},
        ],
    }
    report = build_benefit_evidence_report(tmp_path, execution_report=execution)
    assert report["summaries"]["coverage"]["available"]
    assert report["evidence_level"] == expected_level
    assert not report["downstream_claim_allowed"]
    if expected_level == 4:
        assert report["summaries"]["coverage"]["changes"][0]["added_bins"] == ["30"]
    image.unlink()
    report = build_benefit_evidence_report(tmp_path, execution_report=execution)
    assert report["evidence_level"] == 3
    assert not report["summaries"]["coverage"]["improved"]
