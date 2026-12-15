"""Formatting, cricket notation, and export helper functions."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def format_overs(legal_balls: int | float | None) -> str:
    """Format legal balls bowled into cricket overs notation (e.g., 29 -> '4.5')."""
    if legal_balls is None or (isinstance(legal_balls, float) and math.isnan(legal_balls)):
        return "N/A"
    balls = int(legal_balls)
    if balls < 0:
        return "N/A"
    return f"{balls // 6}.{balls % 6}"


def safe_divide(numerator: float, denominator: float) -> float | None:
    """Return numerator / denominator, or None when denominator is zero or NaN."""
    if denominator is None or pd.isna(denominator) or denominator == 0:
        return None
    if numerator is None or pd.isna(numerator):
        return None
    return float(numerator) / float(denominator)


def format_metric(value: Any, decimals: int = 2, suffix: str = "", na_text: str = "N/A") -> str:
    """Format a numeric metric cleanly, distinguishing missing/N/A from zero."""
    if value is None or (isinstance(value, (float, np.floating)) and np.isnan(value)):
        return na_text
    if pd.isna(value):
        return na_text
    return f"{float(value):.{decimals}f}{suffix}"


def format_int(value: Any, na_text: str = "N/A") -> str:
    """Format an integer count, returning na_text when missing."""
    if value is None or pd.isna(value):
        return na_text
    return f"{int(value):,}"


def format_best_bowling(wickets: Any, runs: Any, na_text: str = "N/A") -> str:
    """Format best bowling figures as 'W/R'."""
    if wickets is None or runs is None or pd.isna(wickets) or pd.isna(runs):
        return na_text
    return f"{int(wickets)}/{int(runs)}"


def assign_phase(overs: pd.Series) -> pd.Series:
    """Categorize 1-indexed overs into T20 match phases."""
    numeric_overs = pd.to_numeric(overs, errors="coerce")
    conditions = [
        numeric_overs.between(1, 6, inclusive="both"),
        numeric_overs.between(7, 15, inclusive="both"),
        numeric_overs >= 16,
    ]
    choices = ["Powerplay (1-6)", "Middle (7-15)", "Death (16-20)"]
    return pd.Series(np.select(conditions, choices, default="Other"), index=overs.index)


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes for Streamlit download buttons."""
    return df.to_csv(index=False).encode("utf-8")


def sanitize_filename_part(value: str) -> str:
    """Convert arbitrary user/filter text into a safe filename token."""
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(value).strip())
    return cleaned.strip("_") or "all"
