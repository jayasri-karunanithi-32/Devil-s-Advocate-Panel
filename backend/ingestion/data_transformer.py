"""Data transformation and separation into structured SQL records."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from .config import DatasetSpec
from .data_validator import ValidationResult
from .logger import get_stage_logger

_BOOL_TRUE = {"true", "1", "yes", "y"}


@dataclass
class TransformedRecord:
    """Normalized record ready for SQL upsert and/or semantic document building."""

    id: str
    dataset_name: str
    domain: str
    record_key: str
    entity_name: Optional[str]
    country_code: Optional[str]
    country_name: Optional[str]
    year: Optional[int]
    industry: Optional[str]
    funding_stage: Optional[str]
    metrics: dict[str, Any]
    attributes: dict[str, Any]
    raw_row: dict[str, Any]


def _parse_float(value: str) -> Optional[float]:
    if not value:
        return None
    return float(value)


def _parse_int(value: str) -> Optional[int]:
    if not value:
        return None
    return int(float(value))


def _parse_bool(value: str) -> Optional[bool]:
    if not value:
        return None
    return value.lower() in _BOOL_TRUE


def _first_present(row: dict[str, Any], candidates: tuple[str, ...]) -> Optional[str]:
    for col in candidates:
        val = row.get(col)
        if val not in (None, ""):
            return str(val)
    return None


def _build_record_key(dataset_name: str, spec: DatasetSpec, row: dict[str, Any], row_index: int) -> str:
    parts = [str(row.get(col, "")).strip() for col in spec.key_columns if row.get(col, "") not in (None, "")]
    if parts:
        return f"{dataset_name}:{'|'.join(parts)}"
    return f"{dataset_name}:row-{row_index}"


def _hash_id(record_key: str) -> str:
    return hashlib.sha256(record_key.encode("utf-8")).hexdigest()[:32]


def _normalize_fields(
    spec: DatasetSpec,
    raw_row: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    typed: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    attributes: dict[str, Any] = {}
    numeric_set = set(spec.numeric_columns)
    int_set = set(spec.integer_columns)
    bool_set = set(spec.boolean_columns)

    for key, raw_val in raw_row.items():
        if key in numeric_set:
            val = _parse_float(raw_val)
            typed[key] = val
            if val is not None:
                metrics[key] = val
        elif key in int_set:
            val = _parse_int(raw_val)
            typed[key] = val
            if val is not None:
                metrics[key] = val
        elif key in bool_set:
            val = _parse_bool(raw_val)
            typed[key] = val
            if val is not None:
                attributes[key] = val
        else:
            val = raw_val if raw_val != "" else None
            typed[key] = val
            if val is not None:
                attributes[key] = val
    return typed, metrics, attributes


def transform_row(
    dataset_name: str,
    spec: DatasetSpec,
    row_index: int,
    raw_row: dict[str, str],
) -> TransformedRecord:
    """Normalize a validated CSV row into typed metrics and attributes."""
    typed, metrics, attributes = _normalize_fields(spec, raw_row)
    record_key = _build_record_key(dataset_name, spec, typed, row_index)
    entity_name = _first_present(
        typed,
        ("Company_Name", "company_name", "Startup Name", "TableName", "INDICATOR_NAME", "Job_Title", "Company_ID"),
    )
    country_code = _first_present(typed, ("Country_Code", "Country Code"))
    country_name = _first_present(typed, ("Country_Name", "Country", "country", "TableName", "Location"))
    year = typed.get("Year") if isinstance(typed.get("Year"), int) else typed.get("Founding_Year")
    industry = _first_present(typed, ("Industry", "Industry Vertical", "category", "Domain"))
    funding_stage = _first_present(typed, ("Funding_Stage", "funding_stage", "InvestmentnType"))

    return TransformedRecord(
        id=_hash_id(record_key),
        dataset_name=dataset_name,
        domain=spec.domain,
        record_key=record_key,
        entity_name=entity_name,
        country_code=country_code,
        country_name=country_name,
        year=year if isinstance(year, int) else None,
        industry=industry,
        funding_stage=funding_stage,
        metrics=metrics,
        attributes=attributes,
        raw_row=typed,
    )


def transform_dataset(
    validation: ValidationResult,
    spec: DatasetSpec,
    *,
    logger: Optional[logging.Logger] = None,
    progress_interval: int = 5000,
) -> list[TransformedRecord]:
    """Transform and deduplicate all valid rows in a dataset into normalized records."""
    log = get_stage_logger("DATA", logger)
    total = len(validation.valid_rows)
    started = time.perf_counter()
    log.info("Transforming %d validated records for %s...", total, validation.dataset_name)

    deduped: dict[str, TransformedRecord] = {}
    for idx, (row_index, row) in enumerate(validation.valid_rows, start=1):
        rec = transform_row(validation.dataset_name, spec, row_index, row)
        deduped[rec.id] = rec
        if total >= progress_interval and idx % progress_interval == 0 and idx < total:
            log.progress(
                "%s transformation: %d/%d records processed (remaining=%d).",
                validation.dataset_name,
                idx,
                total,
                total - idx,
            )

    records = list(deduped.values())
    dupes = total - len(records)
    elapsed = time.perf_counter() - started
    if dupes > 0:
        log.warning(
            "Collapsed %d duplicate key(s) in %s (%d unique records in %.2fs).",
            dupes,
            validation.dataset_name,
            len(records),
            elapsed,
        )
    else:
        log.success(
            "Transformed %d records for %s in %.2fs.",
            len(records),
            validation.dataset_name,
            elapsed,
        )
    return records
