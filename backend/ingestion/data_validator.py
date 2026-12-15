"""Schema and row-level validation for loaded CSV datasets."""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from typing import Optional

from .csv_loader import LoadedDataset
from .logger import get_stage_logger

_BOOL_TRUE = {"true", "1", "yes", "y"}
_BOOL_FALSE = {"false", "0", "no", "n"}


@dataclass
class RowError:
    """Validation error recorded for a single CSV row."""

    row_index: int
    reason: str


@dataclass
class ValidationResult:
    """Validation output for one dataset."""

    dataset_name: str
    total_rows: int
    valid_rows: list[tuple[int, dict[str, str]]] = field(default_factory=list)
    invalid_rows: list[RowError] = field(default_factory=list)

    @property
    def valid_count(self) -> int:
        return len(self.valid_rows)

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_rows)


def _is_valid_float(value: str) -> bool:
    if value == "":
        return True
    try:
        return math.isfinite(float(value))
    except ValueError:
        return False


def _is_valid_int(value: str) -> bool:
    if value == "":
        return True
    try:
        num = float(value)
        return math.isfinite(num) and num.is_integer()
    except ValueError:
        return False


def _is_valid_bool(value: str) -> bool:
    if value == "":
        return True
    return value.lower() in (_BOOL_TRUE | _BOOL_FALSE)


def _validate_row(row: dict[str, str], spec: object, header_set: set[str]) -> list[str]:
    errors: list[str] = []
    for col in spec.required_columns:
        if not row.get(col, ""):
            errors.append(f"missing required '{col}'")
    for col in spec.numeric_columns:
        if col in header_set and not _is_valid_float(row.get(col, "")):
            errors.append(f"invalid float '{col}'={row.get(col)!r}")
    for col in spec.integer_columns:
        if col in header_set and not _is_valid_int(row.get(col, "")):
            errors.append(f"invalid int '{col}'={row.get(col)!r}")
    for col in spec.boolean_columns:
        if col in header_set and not _is_valid_bool(row.get(col, "")):
            errors.append(f"invalid bool '{col}'={row.get(col)!r}")
    return errors


def validate_dataset(
    loaded: LoadedDataset,
    *,
    logger: Optional[logging.Logger] = None,
) -> ValidationResult:
    """Validate dataset headers and individual row field types."""
    log = get_stage_logger("DATA", logger)
    spec = loaded.spec
    header_set = set(loaded.headers)
    missing_cols = [col for col in spec.required_columns if col not in header_set]
    if missing_cols:
        log.error("Dataset '%s' is missing required column(s): %s", loaded.name, ", ".join(missing_cols))
        raise ValueError(
            f"Dataset '{loaded.name}' is missing required column(s): {', '.join(missing_cols)}"
        )

    started = time.perf_counter()
    total = len(loaded.rows)
    log.info("Validating %s (%d records)...", loaded.name, total)
    result = ValidationResult(dataset_name=loaded.name, total_rows=total)

    for idx, row in enumerate(loaded.rows, start=1):
        errors = _validate_row(row, spec, header_set)
        if errors:
            result.invalid_rows.append(RowError(row_index=idx, reason="; ".join(errors)))
        else:
            result.valid_rows.append((idx, row))

    elapsed = time.perf_counter() - started
    if result.invalid_count > 0:
        sample = result.invalid_rows[0]
        log.warning(
            "Validation completed for %s in %.2fs: valid=%d, invalid=%d (first: row %d - %s).",
            loaded.name,
            elapsed,
            result.valid_count,
            result.invalid_count,
            sample.row_index,
            sample.reason,
        )
    else:
        log.success(
            "Data validation completed for %s in %.2fs (valid=%d, invalid=0).",
            loaded.name,
            elapsed,
            result.valid_count,
        )
    return result
