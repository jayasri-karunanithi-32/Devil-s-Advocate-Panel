"""Data ingestion package for the Devil's Advocate Panel."""

from typing import Any

from .config import DATASET_SPECS, DatasetSpec, IngestionConfig, resolve_dataset_dir

__all__ = [
    "DATASET_SPECS",
    "DatasetSpec",
    "IngestionConfig",
    "DatasetIngestionSummary",
    "PipelineReport",
    "resolve_dataset_dir",
    "run_ingestion_pipeline",
]


def __getattr__(name: str) -> Any:
    if name in {"DatasetIngestionSummary", "PipelineReport", "run_ingestion_pipeline"}:
        from . import ingestion_pipeline

        return getattr(ingestion_pipeline, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
