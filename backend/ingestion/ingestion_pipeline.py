"""End-to-end orchestration for the Devil's Advocate Panel data ingestion pipeline."""

from __future__ import annotations

import argparse
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

from .chunker import chunk_documents
from .config import DATASET_SPECS, IngestionConfig
from .csv_loader import load_csv_dataset
from .data_transformer import transform_dataset
from .data_validator import validate_dataset
from .document_builder import build_documents
from .embedding_generator import GeminiEmbeddingGenerator
from .logger import get_logger, get_stage_logger
from .supabase_uploader import SupabaseUploader


@dataclass
class DatasetIngestionSummary:
    """Per-dataset execution metrics."""

    dataset_name: str
    status: str
    rows_loaded: int = 0
    rows_valid: int = 0
    rows_invalid: int = 0
    documents_built: int = 0
    chunks_created: int = 0
    embeddings_generated: int = 0
    embeddings_failed: int = 0
    structured_upserted: int = 0
    structured_failed: int = 0
    chunks_upserted: int = 0
    chunks_failed: int = 0
    duration_sec: float = 0.0
    error_message: Optional[str] = None

    @property
    def total_inserted(self) -> int:
        return self.structured_upserted + self.chunks_upserted

    @property
    def total_failed(self) -> int:
        return self.rows_invalid + self.structured_failed + self.embeddings_failed + self.chunks_failed


@dataclass
class PipelineReport:
    """Aggregated report across all processed datasets."""

    dry_run: bool
    started_at: str
    completed_at: str
    total_duration_sec: float
    datasets: list[DatasetIngestionSummary] = field(default_factory=list)


def _log_final_summary(rag_log, report: PipelineReport) -> None:
    """Emit a structured final summary of all pipeline metrics."""
    datasets_processed = len(report.datasets)
    datasets_failed = sum(1 for d in report.datasets if d.status == "failed")
    total_loaded = sum(d.rows_loaded for d in report.datasets)
    total_docs = sum(d.documents_built for d in report.datasets)
    total_chunks = sum(d.chunks_created for d in report.datasets)
    total_embeddings = sum(d.embeddings_generated for d in report.datasets)
    total_inserted = sum(d.total_inserted for d in report.datasets)
    total_failed = sum(d.total_failed for d in report.datasets)

    if report.dry_run:
        if datasets_failed > 0 or total_failed > 0:
            rag_log.warning(
                "DRY-RUN VALIDATION COMPLETED WITH ERRORS (failed_datasets=%d, failed_records=%d).",
                datasets_failed,
                total_failed,
            )
        else:
            rag_log.success("DRY-RUN VALIDATION COMPLETED SUCCESSFULLY (no external embeddings or DB writes performed).")
    elif datasets_failed == 0 and total_failed == 0:
        rag_log.success("INGESTION COMPLETED SUCCESSFULLY!")
    elif datasets_failed < datasets_processed:
        rag_log.warning("INGESTION COMPLETED WITH WARNINGS/FAILURES.")
    else:
        rag_log.error("INGESTION FAILED.")

    rag_log.info("========== INGESTION SUMMARY ==========")
    rag_log.info("Datasets processed       : %d (failed=%d)", datasets_processed, datasets_failed)
    rag_log.info("Total records loaded     : %d", total_loaded)
    rag_log.info("Documents created        : %d", total_docs)
    rag_log.info("Chunks created           : %d", total_chunks)
    rag_log.info("Embeddings generated     : %d", total_embeddings)
    rag_log.info("Records inserted         : %d", total_inserted)
    rag_log.info("Failed records           : %d", total_failed)
    rag_log.info("Total execution time     : %.2fs", report.total_duration_sec)
    rag_log.info("=======================================")


def _resolve_targets(
    dataset_names: Optional[Iterable[str]],
    cfg: IngestionConfig,
    rag_log: object,
    available_only: bool,
) -> list[str]:
    targets = list(dataset_names) if dataset_names is not None else list(DATASET_SPECS.keys())
    unknown = [name for name in targets if name not in DATASET_SPECS]
    if unknown:
        rag_log.error("Unknown dataset name(s): %s", ", ".join(unknown))
        raise ValueError(f"Unknown dataset name(s): {', '.join(unknown)}")
    if not available_only:
        return targets

    available: list[str] = []
    missing: list[str] = []
    for name in targets:
        if (cfg.dataset_dir / DATASET_SPECS[name].filename).exists():
            available.append(name)
        else:
            missing.append(name)
    if missing:
        rag_log.warning("Skipping %d missing dataset file(s): %s", len(missing), ", ".join(missing))
    return available


def _init_services(
    cfg: IngestionConfig,
    base_logger: object,
    rag_log: object,
    dry_run: bool,
) -> tuple[Optional[SupabaseUploader], Optional[GeminiEmbeddingGenerator]]:
    if dry_run:
        rag_log.info("Dry-run mode active: skipping Supabase connection and Gemini embedding initialization.")
        return None, None

    uploader = SupabaseUploader(
        structured_table=cfg.structured_table,
        chunks_table=cfg.chunks_table,
        runs_table=cfg.runs_table,
        batch_size=cfg.upload_batch_size,
        max_retries=cfg.max_retries,
        retry_base_delay_sec=cfg.retry_base_delay_sec,
        logger=base_logger,
    )
    uploader.verify_connection()

    embedder = GeminiEmbeddingGenerator(
        model=cfg.embedding_model,
        dimensions=cfg.embedding_dimensions,
        batch_size=cfg.embedding_batch_size,
        max_retries=cfg.max_retries,
        retry_base_delay_sec=cfg.retry_base_delay_sec,
        logger=base_logger,
    )
    embedder.verify_initialized()
    return uploader, embedder


def _build_run_payload(
    run_id: str,
    summary: DatasetIngestionSummary,
    ds_started_at: str,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "run_id": run_id,
        "dataset_name": summary.dataset_name,
        "status": summary.status,
        "rows_loaded": summary.rows_loaded,
        "rows_valid": summary.rows_valid,
        "rows_invalid": summary.rows_invalid,
        "structured_upserted": summary.structured_upserted,
        "chunks_upserted": summary.chunks_upserted,
        "started_at": ds_started_at,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    if summary.error_message:
        payload["error_message"] = summary.error_message
    return payload


def _process_dataset(
    name: str,
    index: int,
    total: int,
    cfg: IngestionConfig,
    base_logger: object,
    rag_log: object,
    uploader: Optional[SupabaseUploader],
    embedder: Optional[GeminiEmbeddingGenerator],
    dry_run: bool,
) -> DatasetIngestionSummary:
    spec = DATASET_SPECS[name]
    run_id = str(uuid.uuid4())
    ds_started_at = datetime.now(timezone.utc).isoformat()
    ds_start_perf = time.perf_counter()
    summary = DatasetIngestionSummary(dataset_name=name, status="pending")
    rag_log.info("--- Dataset %d/%d: %s (domain=%s) ---", index, total, name, spec.domain)

    try:
        loaded = load_csv_dataset(name, spec, cfg.dataset_dir, logger=base_logger)
        summary.rows_loaded = len(loaded.rows)
        validation = validate_dataset(loaded, logger=base_logger)
        summary.rows_valid = validation.valid_count
        summary.rows_invalid = validation.invalid_count

        records = transform_dataset(validation, spec, logger=base_logger)
        documents = build_documents(records, spec, logger=base_logger)
        summary.documents_built = len(documents)
        chunks = chunk_documents(
            documents,
            chunk_size=cfg.chunk_size,
            chunk_overlap=cfg.chunk_overlap,
            logger=base_logger,
        )
        summary.chunks_created = len(chunks)

        if dry_run:
            summary.status = "dry_run_ok"
        else:
            assert embedder is not None and uploader is not None
            if spec.include_structured and records:
                summary.structured_upserted, summary.structured_failed = uploader.upload_structured_records(records)
            if chunks:
                embedded_chunks, failed_emb = embedder.embed_chunks(chunks)
                summary.embeddings_generated = len(embedded_chunks)
                summary.embeddings_failed = len(failed_emb)
                if embedded_chunks:
                    summary.chunks_upserted, summary.chunks_failed = uploader.upload_embedded_chunks(embedded_chunks)
            summary.status = "completed" if summary.total_failed == 0 else "completed_with_errors"
            uploader.record_run(_build_run_payload(run_id, summary, ds_started_at))
    except Exception as exc:
        summary.status = "failed"
        summary.error_message = f"{type(exc).__name__}: {exc}"
        rag_log.error("Dataset '%s' failed: %s", name, summary.error_message)
        if not dry_run and uploader is not None:
            uploader.record_run(_build_run_payload(run_id, summary, ds_started_at))

    summary.duration_sec = time.perf_counter() - ds_start_perf
    rag_log.info(
        "Finished %s in %.2fs (status=%s, inserted=%d, failed=%d).",
        name,
        summary.duration_sec,
        summary.status,
        summary.total_inserted,
        summary.total_failed,
    )
    return summary


def run_ingestion_pipeline(
    config: Optional[IngestionConfig] = None,
    *,
    dataset_names: Optional[Iterable[str]] = None,
    dry_run: bool = False,
    available_only: bool = False,
) -> PipelineReport:
    """Execute the full ingestion pipeline (or a dry-run validation pass)."""
    cfg = config or IngestionConfig()
    cfg.validate()

    base_logger = get_logger("ingestion", level=cfg.log_level, log_file=cfg.log_file)
    rag_log = get_stage_logger("RAG", base_logger)
    targets = _resolve_targets(dataset_names, cfg, rag_log, available_only)

    pipeline_start = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat()
    rag_log.info("Initializing Devil's Advocate Panel ingestion...")
    rag_log.info(
        "Pipeline config: datasets=%d, dry_run=%s, embedding_model=%s, dimensions=%d, chunk_size=%d, overlap=%d",
        len(targets),
        dry_run,
        cfg.embedding_model,
        cfg.embedding_dimensions,
        cfg.chunk_size,
        cfg.chunk_overlap,
    )

    uploader, embedder = _init_services(cfg, base_logger, rag_log, dry_run)
    summaries = [
        _process_dataset(name, idx, len(targets), cfg, base_logger, rag_log, uploader, embedder, dry_run)
        for idx, name in enumerate(targets, start=1)
    ]

    report = PipelineReport(
        dry_run=dry_run,
        started_at=started_at,
        completed_at=datetime.now(timezone.utc).isoformat(),
        total_duration_sec=time.perf_counter() - pipeline_start,
        datasets=summaries,
    )
    _log_final_summary(rag_log, report)
    return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Devil's Advocate Panel data ingestion pipeline.")
    parser.add_argument(
        "--datasets",
        nargs="*",
        default=None,
        help="Optional subset of dataset names to process (default: all configured).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Load, validate, transform, and chunk without calling Gemini embeddings or Supabase.",
    )
    parser.add_argument(
        "--available-only",
        action="store_true",
        help="Process only datasets whose CSV files exist in the dataset directory.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    run_ingestion_pipeline(
        dataset_names=args.datasets,
        dry_run=args.dry_run,
        available_only=args.available_only,
    )
