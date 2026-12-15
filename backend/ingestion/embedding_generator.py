"""Cloud embedding generation using Gemini's embedding API only."""

from __future__ import annotations

import logging
import math
import os
import re
import time
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from .chunker import DocumentChunk
from .logger import get_stage_logger

load_dotenv()


@dataclass
class EmbeddedChunk:
    """A DocumentChunk paired with its Gemini embedding vector."""

    chunk: DocumentChunk
    embedding: list[float]
    embedding_model: str


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).upper()
    return "429" in text or "RESOURCE_EXHAUSTED" in text


def _parse_retry_delay(exc: Exception) -> Optional[float]:
    text = str(exc)
    match = re.search(r"retry in (\d+(?:\.\d+)?)s", text, re.IGNORECASE)
    if match:
        return min(float(match.group(1)) + 1.5, 90.0)
    match = re.search(r"'retryDelay':\s*'(\d+(?:\.\d+)?)s'", text)
    if match:
        return min(float(match.group(1)) + 1.5, 90.0)
    return None


class GeminiEmbeddingGenerator:
    """Generates vector embeddings via Gemini's cloud embedding API."""

    def __init__(
        self,
        *,
        model: str = "gemini-embedding-001",
        dimensions: int = 768,
        batch_size: int = 50,
        max_retries: int = 4,
        retry_base_delay_sec: float = 1.5,
        api_key: Optional[str] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.model = model.strip()
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.max_retries = max_retries
        self.retry_base_delay_sec = retry_base_delay_sec
        self._api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        self._client: Optional[genai.Client] = None
        self._log = get_stage_logger("EMBEDDING", logger)

    def verify_initialized(self) -> genai.Client:
        """Initialize the Gemini client without exposing API credentials."""
        if not self._api_key:
            self._log.error("GEMINI_API_KEY is not set in environment.")
            raise ValueError("GEMINI_API_KEY is not set. Configure it in .env before generating embeddings.")
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        self._log.info(
            "Gemini embedding service initialized (model=%s, dimensions=%d, batch_size=%d).",
            self.model,
            self.dimensions,
            self.batch_size,
        )
        return self._client

    def _get_client(self) -> genai.Client:
        if self._client is None:
            return self.verify_initialized()
        return self._client

    def _embed_with_retry(
        self,
        texts: list[str],
        *,
        context_label: str,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> list[list[float]]:
        client = self._get_client()
        last_exc: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = client.models.embed_content(
                    model=self.model,
                    contents=texts,
                    config=types.EmbedContentConfig(
                        task_type=task_type,
                        output_dimensionality=self.dimensions,
                    ),
                )
                embeddings = getattr(response, "embeddings", None) or []
                vectors = [list(item.values) for item in embeddings]
                if len(vectors) != len(texts):
                    raise RuntimeError(
                        f"Expected {len(texts)} embeddings from Gemini, got {len(vectors)}."
                    )
                for vec in vectors:
                    if len(vec) != self.dimensions:
                        raise RuntimeError(
                            f"Embedding dimension mismatch: expected {self.dimensions}, got {len(vec)}."
                        )
                    if not all(math.isfinite(x) for x in vec):
                        raise RuntimeError("Gemini returned non-finite embedding values.")
                return vectors
            except Exception as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                exp_delay = self.retry_base_delay_sec * (2 ** (attempt - 1))
                api_delay = _parse_retry_delay(exc) if _is_rate_limit_error(exc) else None
                delay = max(exp_delay, api_delay) if api_delay is not None else exp_delay
                self._log.warning(
                    "Retry %d/%d for %s after %s: %s (waiting %.1fs).",
                    attempt,
                    self.max_retries,
                    context_label,
                    type(exc).__name__,
                    exc,
                    delay,
                )
                time.sleep(delay)

        raise RuntimeError(f"Gemini embedding failed after {self.max_retries} attempts: {last_exc}")

    def embed_query(self, query: str) -> list[float]:
        """Generate a single query embedding for pgvector similarity retrieval."""
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Query text must be non-empty.")
        return self._embed_with_retry(
            [cleaned],
            context_label="retrieval_query",
            task_type="RETRIEVAL_QUERY",
        )[0]

    def _embed_batch_with_fallback(
        self,
        batch: list[DocumentChunk],
        batch_num: int,
        total_batches: int,
    ) -> tuple[list[EmbeddedChunk], list[tuple[DocumentChunk, str]]]:
        texts = [c.content for c in batch]
        try:
            vectors = self._embed_with_retry(texts, context_label=f"batch {batch_num}/{total_batches}")
            return [
                EmbeddedChunk(chunk=c, embedding=vec, embedding_model=self.model)
                for c, vec in zip(batch, vectors)
            ], []
        except Exception as batch_exc:
            if _is_rate_limit_error(batch_exc):
                self._log.error("Batch %d/%d exhausted rate-limit retries: %s", batch_num, total_batches, batch_exc)
                return [], [(chunk, f"{type(batch_exc).__name__}: {batch_exc}") for chunk in batch]
            self._log.warning(
                "Batch %d/%d failed (%s). Activating single-chunk fallback for %d chunks.",
                batch_num,
                total_batches,
                batch_exc,
                len(batch),
            )
        embedded: list[EmbeddedChunk] = []
        failed: list[tuple[DocumentChunk, str]] = []
        for chunk in batch:
            try:
                vec = self._embed_with_retry([chunk.content], context_label=f"fallback chunk {chunk.id}")[0]
                embedded.append(EmbeddedChunk(chunk=chunk, embedding=vec, embedding_model=self.model))
            except Exception as item_exc:
                failed.append((chunk, f"{type(item_exc).__name__}: {item_exc}"))
        return embedded, failed

    def embed_chunks(
        self,
        chunks: list[DocumentChunk],
    ) -> tuple[list[EmbeddedChunk], list[tuple[DocumentChunk, str]]]:
        """Embed chunks in batches with per-item fallback on batch failure."""
        if not chunks:
            self._log.info("No chunks queued for embedding.")
            return [], []

        total_chunks = len(chunks)
        total_batches = math.ceil(total_chunks / self.batch_size)
        started = time.perf_counter()
        self._log.info(
            "Generating Gemini embeddings (chunks=%d, batches=%d, batch_size=%d, dimensions=%d)...",
            total_chunks,
            total_batches,
            self.batch_size,
            self.dimensions,
        )

        embedded: list[EmbeddedChunk] = []
        failed: list[tuple[DocumentChunk, str]] = []
        processed = 0

        for batch_num, start in enumerate(range(0, total_chunks, self.batch_size), start=1):
            batch = chunks[start : start + self.batch_size]
            batch_start = time.perf_counter()
            batch_ok, batch_err = self._embed_batch_with_fallback(batch, batch_num, total_batches)
            embedded.extend(batch_ok)
            failed.extend(batch_err)
            processed += len(batch)
            self._log.progress(
                "Embedding batch %d/%d completed in %.2fs (processed=%d, succeeded=%d, failed=%d, remaining=%d).",
                batch_num,
                total_batches,
                time.perf_counter() - batch_start,
                processed,
                len(embedded),
                len(failed),
                total_chunks - processed,
            )

        self._log_embedding_summary(embedded, failed, time.perf_counter() - started)
        return embedded, failed

    def _log_embedding_summary(
        self,
        embedded: list[EmbeddedChunk],
        failed: list[tuple[DocumentChunk, str]],
        total_elapsed: float,
    ) -> None:
        if failed and not embedded:
            self._log.error("All %d embeddings failed in %.2fs.", len(failed), total_elapsed)
        elif failed:
            self._log.warning(
                "Embeddings completed with partial failures in %.2fs (succeeded=%d, failed=%d).",
                total_elapsed,
                len(embedded),
                len(failed),
            )
        else:
            self._log.success(
                "Embeddings generated in %.2fs (total=%d, dimensions=%d).",
                total_elapsed,
                len(embedded),
                self.dimensions,
            )
