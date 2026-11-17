"""Compare observed training metadata with the exported augmented dataset."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

from saga.core.config import load_dataset_config
from saga.core.protocol import UNKNOWN
from saga.data.loader import load_samples


def measure_metadata_coverage(recipe: dict[str, Any], export: dict[str, Any]) -> dict[str, Any]:
    """Measure coverage changes; a recipe or manifest alone is not improvement."""
    config_path = (recipe.get("inputs") or {}).get("dataset_config")
    export_dir = export.get("output_dir")
    if export.get("status") != "succeeded" or not config_path or not export_dir:
        return {"available": False, "improved": False}
    manifest = Path(export_dir) / "manifest.jsonl"
    try:
        samples = load_samples(load_dataset_config(config_path), read_image_size=False)
        baseline = [sample.to_dict() for sample in samples if sample.split == "train"]
        with manifest.open(encoding="utf-8") as handle:
            generated = [json.loads(line) for line in handle if line.strip()]
        generated = [
            row
            for row in generated
            if (row.get("metadata") or {}).get("generated") and Path((row.get("image") or {}).get("path", "")).is_file()
        ]
        if not baseline or not generated:
            return {"available": False, "improved": False}
        changes = []
        for metadata_field in ("class", "polarization", "azimuth_deg"):
            before = observed_bins(baseline, metadata_field)
            additions = observed_bins(generated, metadata_field)
            after = before + additions
            new_bins = sorted(set(after) - set(before))
            # Unknown baseline semantics cannot establish a pre-existing deficit.
            if metadata_field != "class" and before and new_bins:
                changes.append(
                    {
                        "field": metadata_field,
                        "metric": "observed_bins",
                        "before": len(before),
                        "after": len(after),
                        "added_bins": new_bins,
                    }
                )
            if metadata_field == "class" and len(before) > 1:
                before_ratio = min(before.values()) / max(before.values())
                after_counts = [after[key] for key in before]
                after_ratio = min(after_counts) / max(after_counts)
                if after_ratio > before_ratio:
                    changes.append(
                        {
                            "field": "class",
                            "metric": "minority_majority_ratio",
                            "before": before_ratio,
                            "after": after_ratio,
                        }
                    )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return {"available": False, "improved": False, "reason": str(exc)}
    return {
        "available": True,
        "improved": bool(changes),
        "baseline_count": len(baseline),
        "generated_count": len(generated),
        "dataset_config": str(config_path),
        "manifest": str(manifest),
        "azimuth_bin_width_deg": 10,
        "changes": changes,
        "scope": "Observed metadata coverage; this does not establish physical validity or task gain.",
    }


def observed_bins(rows: list[dict[str, Any]], metadata_field: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for row in rows:
        metadata = row.get("metadata") or {}
        value = metadata.get(metadata_field)
        if metadata_field == "class":
            value = value or (row.get("label") or {}).get("class_name")
        if value in (None, "", UNKNOWN):
            continue
        if metadata_field == "azimuth_deg":
            try:
                angle = float(value)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(angle):
                continue
            key = str(int((angle % 360) // 10) * 10)
        else:
            key = str(value).strip().lower()
        counts[key] += 1
    return counts
