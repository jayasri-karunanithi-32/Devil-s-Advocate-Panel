"""Configuration and dataset specifications for the ingestion pipeline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def resolve_dataset_dir(override: Optional[str] = None) -> Path:
    """Resolve dataset directory, supporting both `datasets/` and existing `dataset/`."""
    if override:
        return Path(override).expanduser().resolve()

    env_dir = os.getenv("INGESTION_DATASET_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()

    preferred = BACKEND_ROOT / "datasets"
    if preferred.exists():
        return preferred
    return BACKEND_ROOT / "dataset"


@dataclass(frozen=True)
class DatasetSpec:
    """Schema and routing metadata for one cleaned CSV dataset."""

    filename: str
    domain: str
    required_columns: tuple[str, ...]
    numeric_columns: tuple[str, ...] = ()
    integer_columns: tuple[str, ...] = ()
    boolean_columns: tuple[str, ...] = ()
    semantic_columns: tuple[str, ...] = ()
    key_columns: tuple[str, ...] = ()
    include_structured: bool = True
    include_semantic: bool = True


DATASET_SPECS: dict[str, DatasetSpec] = {
    "country_metadata": DatasetSpec(
        filename="country_metadata.csv",
        domain="macro_metadata",
        required_columns=("Country Code", "TableName"),
        semantic_columns=("Country Code", "TableName", "Region", "IncomeGroup", "SpecialNotes"),
        key_columns=("Country Code",),
    ),
    "cpi_indicator_metadata": DatasetSpec(
        filename="cpi_indicator_metadata.csv",
        domain="macro_metadata",
        required_columns=("INDICATOR_CODE", "INDICATOR_NAME"),
        semantic_columns=("INDICATOR_CODE", "INDICATOR_NAME", "SOURCE_NOTE", "SOURCE_ORGANIZATION"),
        key_columns=("INDICATOR_CODE",),
    ),
    "gdp_indicator_metadata": DatasetSpec(
        filename="gdp_indicator_metadata.csv",
        domain="macro_metadata",
        required_columns=("INDICATOR_CODE", "INDICATOR_NAME"),
        semantic_columns=("INDICATOR_CODE", "INDICATOR_NAME", "SOURCE_NOTE", "SOURCE_ORGANIZATION"),
        key_columns=("INDICATOR_CODE",),
    ),
    "insight_data1": DatasetSpec(
        filename="insight_data1.csv",
        domain="insight_jobs",
        required_columns=("Job_Title", "Industry", "Location"),
        numeric_columns=("Salary_USD",),
        semantic_columns=(
            "Job_Title",
            "Industry",
            "Company_Size",
            "Location",
            "AI_Adoption_Level",
            "Automation_Risk",
            "Required_Skills",
            "Remote_Friendly",
            "Job_Growth_Projection",
        ),
        key_columns=("Job_Title", "Industry", "Location"),
    ),
    "insight_data2": DatasetSpec(
        filename="insight_data2.csv",
        domain="insight_companies",
        required_columns=("company_name", "category", "description"),
        integer_columns=("founded_year",),
        semantic_columns=(
            "company_name",
            "domain",
            "category",
            "description",
            "pricing_model",
            "funding_stage",
            "country",
            "headcount_estimate",
            "tech_stack",
        ),
        key_columns=("company_name", "domain"),
    ),
    "quant_data1": DatasetSpec(
        filename="quant_data1.csv",
        domain="quant_funding",
        required_columns=("Startup Name",),
        numeric_columns=("Amount in USD",),
        boolean_columns=("Amount_Is_At_Least",),
        semantic_columns=(
            "Startup Name",
            "Industry Vertical",
            "SubVertical",
            "City  Location",
            "Investors Name",
            "InvestmentnType",
            "Remarks",
            "Date dd/mm/yyyy",
        ),
        key_columns=("Startup Name", "Date dd/mm/yyyy", "InvestmentnType"),
    ),
    "quant_data2": DatasetSpec(
        filename="quant_data2.csv",
        domain="quant_macro_cpi",
        required_columns=("Country_Name", "Country_Code", "Indicator_Code", "Year"),
        numeric_columns=("Inflation_Rate_Percent",),
        integer_columns=("Year",),
        key_columns=("Country_Code", "Indicator_Code", "Year"),
        include_structured=True,
        include_semantic=False,
    ),
    "quant_data3": DatasetSpec(
        filename="quant_data3.csv",
        domain="quant_macro_gdp",
        required_columns=("Country_Name", "Country_Code", "Indicator_Code", "Year"),
        numeric_columns=("GDP_Growth_Percent",),
        integer_columns=("Year",),
        key_columns=("Country_Code", "Indicator_Code", "Year"),
        include_structured=True,
        include_semantic=False,
    ),
    "verdict_data1": DatasetSpec(
        filename="verdict_data1.csv",
        domain="verdict_startups",
        required_columns=("Startup_ID", "Company_Name", "Industry"),
        numeric_columns=(
            "Last_Funding_Amount_USD_Millions",
            "Number_of_Employees",
            "Market_Size_Billion_USD",
        ),
        integer_columns=("Founding_Year",),
        semantic_columns=(
            "Company_Name",
            "Industry",
            "One_Line_Pitch",
            "Headquarters_Location",
            "Funding_Stage",
            "Core_Technology",
            "CEO_Name",
        ),
        key_columns=("Startup_ID",),
    ),
    "verdict_data2": DatasetSpec(
        filename="verdict_data2.csv",
        domain="verdict_financials",
        required_columns=("Company_ID", "Domain", "Funding_Stage"),
        numeric_columns=(
            "Total_Funding_USD_Millions",
            "Valuation_USD_Millions",
            "Revenue_ARR_Millions",
            "Monthly_Burn_Rate_Millions",
            "Runway_Months_2024",
        ),
        integer_columns=(
            "Founding_Year",
            "Peak_Headcount_2023",
            "Layoffs_2024_2025",
            "Current_Headcount_2026",
        ),
        semantic_columns=(
            "Company_ID",
            "Domain",
            "Country",
            "City",
            "Funding_Stage",
            "Investor_Tier",
            "AI_Adoption_Level",
            "Acquisition_Status",
        ),
        key_columns=("Company_ID",),
    ),
}


@dataclass
class IngestionConfig:
    """Runtime configuration for the ingestion pipeline."""

    dataset_dir: Path = field(default_factory=resolve_dataset_dir)
    embedding_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
    )
    embedding_dimensions: int = field(
        default_factory=lambda: int(os.getenv("GEMINI_EMBEDDING_DIMENSIONS", "768"))
    )
    chunk_size: int = field(
        default_factory=lambda: int(os.getenv("INGESTION_CHUNK_SIZE", "800"))
    )
    chunk_overlap: int = field(
        default_factory=lambda: int(os.getenv("INGESTION_CHUNK_OVERLAP", "120"))
    )
    embedding_batch_size: int = field(
        default_factory=lambda: int(os.getenv("INGESTION_EMBEDDING_BATCH_SIZE", "50"))
    )
    upload_batch_size: int = field(
        default_factory=lambda: int(os.getenv("INGESTION_UPLOAD_BATCH_SIZE", "250"))
    )
    max_retries: int = field(
        default_factory=lambda: int(os.getenv("INGESTION_MAX_RETRIES", "4"))
    )
    retry_base_delay_sec: float = field(
        default_factory=lambda: float(os.getenv("INGESTION_RETRY_BASE_DELAY", "1.5"))
    )
    structured_table: str = field(
        default_factory=lambda: os.getenv("SUPABASE_STRUCTURED_TABLE", "structured_records").strip()
    )
    chunks_table: str = field(
        default_factory=lambda: os.getenv("SUPABASE_CHUNKS_TABLE", "document_chunks").strip()
    )
    runs_table: str = field(
        default_factory=lambda: os.getenv("SUPABASE_RUNS_TABLE", "ingestion_runs").strip()
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("INGESTION_LOG_LEVEL", "INFO").strip()
    )
    log_file: Optional[Path] = None

    def validate(self) -> None:
        """Validate runtime configuration values."""
        if not self.dataset_dir.exists():
            raise FileNotFoundError(f"Dataset directory does not exist: {self.dataset_dir}")
        if self.embedding_dimensions <= 0:
            raise ValueError("embedding_dimensions must be positive.")
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be positive.")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")
        if self.embedding_batch_size <= 0 or self.upload_batch_size <= 0:
            raise ValueError("Batch sizes must be positive.")
        if self.max_retries < 1:
            raise ValueError("max_retries must be at least 1.")
