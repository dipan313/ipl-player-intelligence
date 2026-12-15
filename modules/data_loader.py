"""CSV dataset loading and validation orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import pandas as pd

from config.settings import DEFAULT_DELIVERIES_PATH, DEFAULT_MATCHES_PATH
from modules.data_cleaner import clean_datasets
from utils.validators import (
    validate_dataset_pair,
    validate_deliveries_df,
    validate_matches_df,
)


@dataclass
class DatasetBundle:
    """Container holding raw, validated, and cleaned IPL datasets."""

    is_loaded: bool
    source_label: str
    raw_matches: pd.DataFrame = field(default_factory=pd.DataFrame)
    raw_deliveries: pd.DataFrame = field(default_factory=pd.DataFrame)
    matches: pd.DataFrame = field(default_factory=pd.DataFrame)
    deliveries: pd.DataFrame = field(default_factory=pd.DataFrame)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    renamed_columns: dict[str, dict[str, str]] = field(default_factory=dict)
    dataset_key: str = ""


def _read_csv_safe(source: Path | BinaryIO, label: str) -> tuple[pd.DataFrame | None, str | None]:
    """Read a CSV file safely from a Path or uploaded stream."""
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        df = pd.read_csv(source, low_memory=False)
        return df, None
    except pd.errors.EmptyDataError:
        return None, f"{label} is empty (no rows or headers found)."
    except pd.errors.ParserError as exc:
        return None, f"{label} could not be parsed as a valid CSV ({exc})."
    except UnicodeDecodeError:
        return None, f"{label} is not UTF-8 encoded or is not a text CSV file."
    except FileNotFoundError:
        return None, f"{label} was not found."
    except Exception as exc:  # pragma: no cover - defensive fallback
        return None, f"Failed to read {label}: {exc}"


def validate_uploaded_csv_name(filename: str) -> bool:
    """Verify an uploaded file has a .csv extension (SRS Section 9.4)."""
    return str(filename).strip().lower().endswith(".csv")


def load_and_prepare_datasets(
    matches_source: Path | BinaryIO | None = None,
    deliveries_source: Path | BinaryIO | None = None,
    source_label: str = "Default project data/ directory",
    merge_rebrands: bool = False,
    dataset_key: str = "",
) -> DatasetBundle:
    """Load, validate, normalize, and clean matches + deliveries CSV datasets."""
    m_src = matches_source if matches_source is not None else DEFAULT_MATCHES_PATH
    d_src = deliveries_source if deliveries_source is not None else DEFAULT_DELIVERIES_PATH

    if isinstance(m_src, Path) and not m_src.exists():
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=[f"Default matches dataset not found at {m_src}."],
        )
    if isinstance(d_src, Path) and not d_src.exists():
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=[f"Default deliveries dataset not found at {d_src}."],
        )

    raw_matches, m_err = _read_csv_safe(m_src, "matches.csv")
    if m_err or raw_matches is None:
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=[m_err or "Failed to load matches.csv."],
        )

    raw_deliveries, d_err = _read_csv_safe(d_src, "deliveries.csv")
    if d_err or raw_deliveries is None:
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=[d_err or "Failed to load deliveries.csv."],
        )

    norm_matches, m_val = validate_matches_df(raw_matches)
    norm_deliveries, d_val = validate_deliveries_df(raw_deliveries)

    errors = [*m_val.errors, *d_val.errors]
    warnings = [*m_val.warnings, *d_val.warnings]
    renamed = {
        "matches": m_val.renamed_columns,
        "deliveries": d_val.renamed_columns,
    }

    if errors:
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=errors,
            warnings=warnings,
            renamed_columns=renamed,
            dataset_key=dataset_key,
        )

    pair_val = validate_dataset_pair(norm_matches, norm_deliveries)
    errors.extend(pair_val.errors)
    warnings.extend(pair_val.warnings)

    if errors:
        return DatasetBundle(
            is_loaded=False,
            source_label=source_label,
            errors=errors,
            warnings=warnings,
            renamed_columns=renamed,
            dataset_key=dataset_key,
        )

    clean_matches, clean_deliveries = clean_datasets(
        norm_matches,
        norm_deliveries,
        merge_rebrands=merge_rebrands,
    )

    resolved_key = dataset_key or f"{source_label}|rebrands={int(merge_rebrands)}|{len(clean_matches)}|{len(clean_deliveries)}"
    return DatasetBundle(
        is_loaded=True,
        source_label=source_label,
        matches=clean_matches,
        deliveries=clean_deliveries,
        errors=[],
        warnings=warnings,
        renamed_columns=renamed,
        dataset_key=resolved_key,
    )
