"""Batch upsert operations to Supabase PostgreSQL + pgvector."""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timezone
from typing import Any, Optional

from database.supabase import check_supabase_connection, format_supabase_error, get_supabase_client

from .data_transformer import TransformedRecord
from .embedding_generator import EmbeddedChunk
from .logger import get_stage_logger


class SupabaseUploader:
    """Uploads structured records, document chunks, and run audits via the shared client."""

    def __init__(
        self,
        *,
        structured_table: str = "structured_records",
        chunks_table: str = "document_chunks",
        runs_table: str = "ingestion_runs",
        batch_size: int = 250,
        max_retries: int = 4,
        retry_base_delay_sec: float = 1.5,
        client: Optional[Any] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.structured_table = structured_table
        self.chunks_table = chunks_table
        self.runs_table = runs_table
        self.batch_size = batch_size
        self.max_retries = max_retries
        self.retry_base_delay_sec = retry_base_delay_sec
        self._client = client
        self._log = get_stage_logger("DATABASE", logger)

    def verify_connection(self) -> Any:
        """Initialize the shared Supabase client and verify schema reachability."""
        status = check_supabase_connection()
        if not status.get("connected"):
            err = status.get("error", "Unknown Supabase connection error")
            self._log.error("Supabase connection failed: %s", err)
            raise ConnectionError(err)
        if not status.get("schema_ready"):
            msg = status.get("message", "Supabase schema is not initialized.")
            self._log.error("%s", msg)
            raise RuntimeError(msg)
        self._log.info("Supabase connection established and schema verified.")
        return self._get_client()

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = get_supabase_client()
        return self._client

    def _upsert_batch(self, table: str, rows: list[dict[str, Any]], *, batch_label: str) -> None:
        client = self._get_client()
        last_exc: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                client.table(table).upsert(rows, on_conflict="id").execute()
                return
            except Exception as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                delay = self.retry_base_delay_sec * (2 ** (attempt - 1))
                self._log.warning(
                    "Retry %d/%d for Supabase upsert '%s' (%s) after %s (waiting %.1fs).",
                    attempt,
                    self.max_retries,
                    table,
                    batch_label,
                    format_supabase_error(exc),
                    delay,
                )
                time.sleep(delay)

        raise RuntimeError(
            f"Supabase upsert to '{table}' failed after {self.max_retries} attempts: "
            f"{format_supabase_error(last_exc) if last_exc else 'unknown error'}"
        )

    def _deduplicate_payloads(self, table: str, payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: dict[str, dict[str, Any]] = {}
        for row in payloads:
            row_id = str(row["id"])
            deduped[row_id] = row
        removed = len(payloads) - len(deduped)
        if removed > 0:
            self._log.warning("Deduplicated %d duplicate id(s) before upserting to '%s'.", removed, table)
        return list(deduped.values())

    def _log_upload_summary(self, table: str, uploaded: int, failed: int, total_elapsed: float) -> None:
        if failed and not uploaded:
            self._log.error("All %d records failed to insert into '%s' (%.2fs).", failed, table, total_elapsed)
        elif failed:
            self._log.warning(
                "Upload to '%s' finished with partial failures in %.2fs (inserted=%d, failed=%d).",
                table,
                total_elapsed,
                uploaded,
                failed,
            )
        else:
            self._log.success("All %d verified records inserted into '%s' in %.2fs.", uploaded, table, total_elapsed)

    def _upload_in_batches(self, table: str, payloads: list[dict[str, Any]]) -> tuple[int, int]:
        if not payloads:
            self._log.info("No records to upload to '%s'.", table)
            return 0, 0

        unique_payloads = self._deduplicate_payloads(table, payloads)
        total_rows = len(unique_payloads)
        total_batches = math.ceil(total_rows / self.batch_size)
        started = time.perf_counter()
        self._log.info(
            "Uploading %d records to Supabase table '%s' (batches=%d, batch_size=%d)...",
            total_rows,
            table,
            total_batches,
            self.batch_size,
        )

        uploaded = 0
        failed = 0
        processed = 0
        for batch_num, start in enumerate(range(0, total_rows, self.batch_size), start=1):
            batch = unique_payloads[start : start + self.batch_size]
            batch_start = time.perf_counter()
            batch_label = f"batch {batch_num}/{total_batches}"
            try:
                self._upsert_batch(table, batch, batch_label=batch_label)
                uploaded += len(batch)
            except Exception as exc:
                failed += len(batch)
                self._log.error("Supabase %s failed for '%s': %s", batch_label, table, exc)
            processed += len(batch)
            self._log.progress(
                "Database batch %d/%d for '%s' in %.2fs (inserted=%d, failed=%d, remaining=%d).",
                batch_num,
                total_batches,
                table,
                time.perf_counter() - batch_start,
                uploaded,
                failed,
                total_rows - processed,
            )

        self._log_upload_summary(table, uploaded, failed, time.perf_counter() - started)
        return uploaded, failed

    def upload_structured_records(self, records: list[TransformedRecord]) -> tuple[int, int]:
        """Upsert structured numerical/tabular records for SQL retrieval."""
        now_iso = datetime.now(timezone.utc).isoformat()
        payloads = [
            {
                "id": rec.id,
                "dataset_name": rec.dataset_name,
                "domain": rec.domain,
                "record_key": rec.record_key,
                "entity_name": rec.entity_name,
                "country_code": rec.country_code,
                "country_name": rec.country_name,
                "year": rec.year,
                "industry": rec.industry,
                "funding_stage": rec.funding_stage,
                "metrics": rec.metrics,
                "attributes": rec.attributes,
                "updated_at": now_iso,
            }
            for rec in records
        ]
        return self._upload_in_batches(self.structured_table, payloads)

    def upload_embedded_chunks(self, embedded_chunks: list[EmbeddedChunk]) -> tuple[int, int]:
        """Upsert semantic document chunks and Gemini embeddings for vector retrieval."""
        now_iso = datetime.now(timezone.utc).isoformat()
        payloads = [
            {
                "id": item.chunk.id,
                "document_id": item.chunk.document_id,
                "dataset_name": item.chunk.dataset_name,
                "domain": item.chunk.domain,
                "chunk_index": item.chunk.chunk_index,
                "total_chunks": item.chunk.total_chunks,
                "content": item.chunk.content,
                "metadata": item.chunk.metadata,
                "embedding": item.embedding,
                "embedding_model": item.embedding_model,
                "updated_at": now_iso,
            }
            for item in embedded_chunks
        ]
        return self._upload_in_batches(self.chunks_table, payloads)

    def record_run(self, run_payload: dict[str, Any]) -> None:
        """Persist an ingestion audit entry in `ingestion_runs`."""
        try:
            client = self._get_client()
            client.table(self.runs_table).upsert(run_payload, on_conflict="run_id").execute()
        except Exception as exc:
            self._log.warning("Could not record ingestion run audit: %s", exc)
