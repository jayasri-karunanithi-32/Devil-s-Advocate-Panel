"""Unit and integration tests for the DEVIL data ingestion pipeline."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database.supabase import format_supabase_error, get_schema_sql, query_similar_chunks
from ingestion.chunker import chunk_documents
from ingestion.config import DATASET_SPECS, IngestionConfig
from ingestion.csv_loader import LoadedDataset
from ingestion.data_transformer import transform_dataset
from ingestion.data_validator import validate_dataset
from ingestion.document_builder import build_documents
from ingestion.embedding_generator import GeminiEmbeddingGenerator, _parse_retry_delay
from ingestion.ingestion_pipeline import run_ingestion_pipeline
from ingestion.supabase_uploader import SupabaseUploader


class TestValidationAndDeduplication(unittest.TestCase):
    """Verify row validation and deterministic duplicate prevention."""

    def test_rejects_nan_inf_and_non_integer_ints(self) -> None:
        spec = DATASET_SPECS["verdict_data1"]
        loaded = LoadedDataset(
            name="verdict_data1",
            spec=spec,
            path=Path("verdict_data1.csv"),
            headers=["Startup_ID", "Company_Name", "Industry", "Founding_Year", "Market_Size_Billion_USD"],
            rows=[
                {"Startup_ID": "S1", "Company_Name": "Acme", "Industry": "AI", "Founding_Year": "2022", "Market_Size_Billion_USD": "12.5"},
                {"Startup_ID": "S2", "Company_Name": "BadFloat", "Industry": "AI", "Founding_Year": "2022", "Market_Size_Billion_USD": "NaN"},
                {"Startup_ID": "S3", "Company_Name": "BadInt", "Industry": "AI", "Founding_Year": "2022.5", "Market_Size_Billion_USD": "10.0"},
            ],
        )
        result = validate_dataset(loaded)
        self.assertEqual(result.valid_count, 1)
        self.assertEqual(result.invalid_count, 2)

    def test_deterministic_ids_and_duplicate_collapsing(self) -> None:
        spec = DATASET_SPECS["country_metadata"]
        loaded = LoadedDataset(
            name="country_metadata",
            spec=spec,
            path=Path("country_metadata.csv"),
            headers=["Country Code", "TableName", "Region"],
            rows=[
                {"Country Code": "IND", "TableName": "India", "Region": "South Asia"},
                {"Country Code": "IND", "TableName": "India", "Region": "South Asia"},
            ],
        )
        val = validate_dataset(loaded)
        records = transform_dataset(val, spec)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].record_key, "country_metadata:IND")


class TestEmbeddingsAndSupabase(unittest.TestCase):
    """Verify embedding dimension checks, uploader deduplication, and RPC retrieval."""

    def test_embedding_dimension_mismatch_raises(self) -> None:
        gen = GeminiEmbeddingGenerator(dimensions=768, max_retries=1, api_key="dummy")
        mock_client = MagicMock()
        mock_client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.1] * 128)]
        )
        gen._client = mock_client
        with self.assertRaises(RuntimeError):
            gen._embed_with_retry(["hello"], context_label="dim_test")

    def test_parse_retry_delay_extracts_api_cooldown(self) -> None:
        exc = RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 52.54s.")
        delay = _parse_retry_delay(exc)
        self.assertIsNotNone(delay)
        self.assertGreaterEqual(delay, 53.0)

    def test_uploader_deduplicates_ids_before_upsert(self) -> None:
        mock_client = MagicMock()
        uploader = SupabaseUploader(batch_size=10, max_retries=1, client=mock_client)
        payloads = [{"id": "dup1", "v": 1}, {"id": "dup1", "v": 2}, {"id": "uniq2", "v": 3}]
        uploaded, failed = uploader._upload_in_batches("structured_records", payloads)
        self.assertEqual((uploaded, failed), (2, 0))
        upserted_rows = mock_client.table.return_value.upsert.call_args[0][0]
        self.assertEqual(len(upserted_rows), 2)

    def test_html_526_error_formatting_and_schema_rpc(self) -> None:
        html_exc = RuntimeError("526 Invalid SSL certificate hibernation-pool-ap-northeast-1.supabase.com <!DOCTYPE html>")
        formatted = format_supabase_error(html_exc)
        self.assertIn("Cloudflare HTTP 526", formatted)
        self.assertNotIn("<!DOCTYPE html>", formatted)

        sql = get_schema_sql(768)
        self.assertIn("VECTOR(768)", sql)
        self.assertIn("CREATE OR REPLACE FUNCTION match_document_chunks", sql)

        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "c1", "similarity": 0.91}]
        )
        rows = query_similar_chunks([0.1] * 768, match_count=3, client=mock_client)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "c1")


class TestEndToEndVerdictQuantInsight(unittest.TestCase):
    """Verify full CSV -> chunking -> embedding pipeline across VERDICT, QUANT, and INSIGHT."""

    def test_dry_run_across_verdict_quant_insight(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            ds_dir = Path(tmpdir)
            (ds_dir / "verdict_data1.csv").write_text(
                "Startup_ID,Company_Name,Industry,One_Line_Pitch,Last_Funding_Amount_USD_Millions\n"
                "V1,NovaAI,AI,Autonomous code review,15.5\n",
                encoding="utf-8",
            )
            (ds_dir / "quant_data1.csv").write_text(
                "Startup Name,Industry Vertical,Amount in USD,Amount_Is_At_Least,Date dd/mm/yyyy,InvestmentnType\n"
                "NovaAI,AI,15500000,false,01/01/2025,Series A\n",
                encoding="utf-8",
            )
            (ds_dir / "quant_data2.csv").write_text(
                "Country_Name,Country_Code,Indicator_Code,Year,Inflation_Rate_Percent\n"
                "India,IND,FP.CPI.TOTL.ZG,2024,4.8\n",
                encoding="utf-8",
            )
            (ds_dir / "insight_data1.csv").write_text(
                "Job_Title,Industry,Location,Salary_USD,AI_Adoption_Level\n"
                "ML Engineer,AI,Bengaluru,65000,High\n",
                encoding="utf-8",
            )

            cfg = IngestionConfig(dataset_dir=ds_dir)
            report = run_ingestion_pipeline(
                cfg,
                dataset_names=["verdict_data1", "quant_data1", "quant_data2", "insight_data1"],
                dry_run=True,
            )
            self.assertEqual(len(report.datasets), 4)
            by_name = {d.dataset_name: d for d in report.datasets}
            self.assertEqual(by_name["verdict_data1"].chunks_created, 1)
            self.assertEqual(by_name["quant_data1"].chunks_created, 1)
            self.assertEqual(by_name["quant_data2"].chunks_created, 0)  # SQL-only
            self.assertEqual(by_name["insight_data1"].chunks_created, 1)


if __name__ == "__main__":
    unittest.main()
