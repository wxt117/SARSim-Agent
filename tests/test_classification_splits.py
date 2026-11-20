from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from PIL import Image

from saga.core.config import load_mapping, save_json
from saga.skills.classification_evaluation.skill import (
    ClassificationEvaluationSkillConfig,
    EvalSample,
    build_train_val_test_split,
    compile_classification_benchmark,
    samples_from_image_folder,
    select_train_like_samples,
    validate_split_integrity,
)
from saga.skills.traditional_augmentation.skill import run_traditional_augmentation_skill


def make_samples(root, split, count, offset=0):
    folder = root / split / "vehicle"
    folder.mkdir(parents=True, exist_ok=True)
    samples = []
    for index in range(count):
        path = folder / f"sample_{index}.png"
        Image.new("L", (16, 16), offset + index).save(path)
        samples.append(EvalSample(path, "vehicle", "hh", "SAR", split=split))
    return samples


def csv_image_contents(folder, filename):
    with (folder / filename).open(newline="") as handle:
        return sorted(Path(row["image_path"]).read_bytes() for row in csv.DictReader(handle))


@pytest.mark.parametrize("test_fraction", [0.0, 0.2])
def test_missing_validation_is_derived_from_train_and_keeps_test(tmp_path, test_fraction):
    train = make_samples(tmp_path, "train", 10)
    test = make_samples(tmp_path, "test", 4, offset=30)
    split = build_train_val_test_split(train + test, ClassificationEvaluationSkillConfig(test_fraction=test_fraction))
    assert {sample.key() for sample in split["test"]} == {sample.key() for sample in test}
    assert {sample.key() for sample in split["train"] + split["val"]} == {sample.key() for sample in train}
    assert split["train"] and split["val"]
    validate_split_integrity(split)


def test_conventional_split_folders_preserve_labels_and_splits(tmp_path):
    for split, offset in [("train", 0), ("val", 20), ("test", 40)]:
        make_samples(tmp_path, split, 3, offset=offset)
    config = ClassificationEvaluationSkillConfig()
    samples = samples_from_image_folder(tmp_path, config, role="baseline")
    assert {sample.article for sample in samples} == {"vehicle"}
    split = build_train_val_test_split(samples, config)
    assert {key: len(value) for key, value in split.items()} == {"train": 3, "val": 3, "test": 3}
    validate_split_integrity(split)


def test_heldout_only_augmentation_is_never_forced_into_train(tmp_path):
    assert not select_train_like_samples(make_samples(tmp_path, "val", 3))


def test_validation_override_does_not_reuse_original_heldout_samples(tmp_path):
    train = make_samples(tmp_path, "train", 8)
    val = make_samples(tmp_path, "val", 3, offset=20)
    test = make_samples(tmp_path, "test", 3, offset=40)
    override = [train[0]]
    split = build_train_val_test_split(train + val + test, ClassificationEvaluationSkillConfig(), override)
    assert {sample.key() for sample in split["train"]} == {sample.key() for sample in train[1:]}
    assert [sample.key() for sample in split["val"]] == [train[0].key()]
    assert {sample.key() for sample in split["test"]} == {sample.key() for sample in test}
    validate_split_integrity(split)


def test_empty_validation_override_does_not_silently_repartition(tmp_path):
    with pytest.raises(ValueError, match="validation dataset"):
        build_train_val_test_split(make_samples(tmp_path, "train", 5), ClassificationEvaluationSkillConfig(), [])


def test_heldout_image_copy_is_rejected_across_splits(tmp_path):
    train = make_samples(tmp_path, "train", 2)
    val = make_samples(tmp_path, "val", 1, offset=50)
    shutil.copyfile(val[0].image_path, train[0].image_path)
    with pytest.raises(ValueError, match="split overlap"):
        validate_split_integrity({"train": train, "val": val, "test": []})


def test_benchmark_rejects_copied_validation_sample_in_augmented_training(tmp_path):
    make_samples(tmp_path / "source", "train", 6)
    val = make_samples(tmp_path / "source", "val", 2, offset=30)
    augmented = tmp_path / "augmented"
    augmented.mkdir()
    shutil.copyfile(val[0].image_path, augmented / "renamed.png")
    dataset_config = tmp_path / "dataset.json"
    save_json(dataset_config, {"root": str(tmp_path / "source"), "splits": {"train": "train", "val": "val"}})
    with pytest.raises(ValueError, match="split overlap"):
        compile_classification_benchmark(
            baseline_dataset=tmp_path / "source", augmented_dataset=augmented,
            val_dataset=None, output_dir=tmp_path / "benchmark", config=ClassificationEvaluationSkillConfig(),
            baseline_dataset_config=dataset_config,
        )
    assert not (tmp_path / "benchmark" / "augmented_project").exists()


def test_valid_benchmark_shares_unchanged_validation_and_test(tmp_path):
    train = make_samples(tmp_path / "source", "train", 8)
    make_samples(tmp_path / "source", "val", 3, offset=30)
    make_samples(tmp_path / "source", "test", 3, offset=50)
    generated = make_samples(tmp_path / "generated", "train", 4, offset=70)
    report = compile_classification_benchmark(
        baseline_dataset=tmp_path / "source", augmented_dataset=tmp_path / "generated",
        val_dataset=None, output_dir=tmp_path / "benchmark", config=ClassificationEvaluationSkillConfig(),
    )
    baseline = tmp_path / "benchmark" / "baseline_project"
    augmented = tmp_path / "benchmark" / "augmented_project"
    assert report["datasets"]["baseline"]["counts"]["train"] == len(train)
    assert report["datasets"]["augmented"]["counts"]["train"] == len(train) + len(generated)
    for filename in ["val.csv", "test.csv"]:
        # Materialized paths differ by branch; compare their source content.
        assert csv_image_contents(baseline, filename) == csv_image_contents(augmented, filename)


def test_training_augmentation_cannot_be_enabled_in_validation(tmp_path):
    with pytest.raises(ValueError, match="held-out validation"):
        compile_classification_benchmark(
            baseline_dataset=tmp_path, augmented_dataset=None, val_dataset=None,
            output_dir=tmp_path / "benchmark",
            config=ClassificationEvaluationSkillConfig(include_augmented_in_validation=True),
        )


@pytest.mark.parametrize("with_config", [True, False])
def test_traditional_augmentation_uses_only_training_sources(tmp_path, with_config):
    train = make_samples(tmp_path / "source", "train", 2)
    make_samples(tmp_path / "source", "val", 2, offset=20)
    make_samples(tmp_path / "source", "test", 2, offset=40)
    dataset_config = tmp_path / "dataset.json"
    save_json(dataset_config, {"root": str(tmp_path / "source"), "splits": {"train": "train", "val": "val", "test": "test"}})
    report = run_traditional_augmentation_skill(
        dataset_root=tmp_path / "source", output_dir=tmp_path / "augmented",
        dataset_config=dataset_config if with_config else None, target_count=5, dry_run=False,
    )
    assert report["status"] == "succeeded"
    items = load_mapping(tmp_path / "augmented" / "augmentation_plan.json")
    assert {item["source_path"] for item in items} <= {sample.key() for sample in train}
    assert {item["split"] for item in items} == {"train"}


def test_heldout_only_dataset_cannot_generate_training_augmentation(tmp_path):
    make_samples(tmp_path / "source", "test", 2)
    with pytest.raises(ValueError, match="No training samples"):
        run_traditional_augmentation_skill(
            dataset_root=tmp_path / "source", output_dir=tmp_path / "augmented", target_count=2, dry_run=False,
        )
