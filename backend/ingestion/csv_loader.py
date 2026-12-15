"""CSV dataset loading utilities."""

from __future__ import annotations

import csv
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from .config import DATASET_SPECS, DatasetSpec
from .logger import get_stage_logger


@dataclass
class LoadedDataset:
    """Raw rows and header loaded from a single CSV file."""

    name: str
    spec: DatasetSpec
    path: Path
    headers: list[str]
    rows: list[dict[str, str]]


def load_csv_dataset(
    name: str,
    spec: DatasetSpec,
    dataset_dir: Path,
    *,
    logger: Optional[logging.Logger] = None,
) -> LoadedDataset:
    """Load a single CSV dataset with UTF-8 BOM handling and trimmed values."""
    log = get_stage_logger("DATA", logger)
    csv_path = dataset_dir / spec.filename
    if not csv_path.exists():
        log.error("Dataset '%s' file not found: %s", name, csv_path)
        raise FileNotFoundError(f"Dataset '{name}' file not found: {csv_path}")

    started = time.perf_counter()
    log.info("Loading %s (%s)...", name, spec.filename)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = [h.strip() for h in (reader.fieldnames or []) if h is not None]
        if not headers:
            log.error("Dataset '%s' has an empty header: %s", name, csv_path)
            raise ValueError(f"Dataset '{name}' has an empty header: {csv_path}")

        rows: list[dict[str, str]] = []
        for raw_row in reader:
            cleaned_row = {
                (k.strip() if k is not None else ""): (v.strip() if isinstance(v, str) else "")
                for k, v in raw_row.items()
                if k is not None
            }
            if any(cleaned_row.values()):
                rows.append(cleaned_row)

    elapsed = time.perf_counter() - started
    log.success("%d records loaded from %s in %.2fs.", len(rows), name, elapsed)

    return LoadedDataset(
        name=name,
        spec=spec,
        path=csv_path,
        headers=headers,
        rows=rows,
    )


def load_all_datasets(
    dataset_dir: Path,
    dataset_names: Optional[Iterable[str]] = None,
) -> dict[str, LoadedDataset]:
    """Load all configured CSV datasets (or a specified subset)."""
    targets = list(dataset_names) if dataset_names is not None else list(DATASET_SPECS.keys())
    unknown = [name for name in targets if name not in DATASET_SPECS]
    if unknown:
        raise ValueError(f"Unknown dataset name(s): {', '.join(unknown)}")

    loaded: dict[str, LoadedDataset] = {}
    for name in targets:
        loaded[name] = load_csv_dataset(name, DATASET_SPECS[name], dataset_dir)
    return loaded
