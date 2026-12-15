"""Schema normalization and strict dataset validation."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from config.settings import (
    DELIVERY_COLUMN_ALIASES,
    MATCH_COLUMN_ALIASES,
    REQUIRED_DELIVERY_COLUMNS,
    REQUIRED_MATCH_COLUMNS,
)


@dataclass
class ValidationResult:
    """Outcome of validating one or both IPL CSV datasets."""

    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    renamed_columns: dict[str, str] = field(default_factory=dict)
    missing_columns: list[str] = field(default_factory=list)


def normalize_column_names(
    df: pd.DataFrame,
    alias_map: dict[str, str],
) -> tuple[pd.DataFrame, dict[str, str]]:
    """Normalize column names using safe, non-destructive alias mappings.

    Never overwrites an already-existing canonical column name or creates duplicates.
    """
    renamed: dict[str, str] = {}
    cleaned_cols = [(col, str(col).strip().lower()) for col in df.columns]
    # Reserve all existing column names (and exact lowercase matches) to avoid collisions
    used_names: set[str] = {str(col) for col in df.columns}
    existing_lower: set[str] = {lower_col for _, lower_col in cleaned_cols}

    rename_dict: dict[str, str] = {}
    for orig_col, lower_col in cleaned_cols:
        if lower_col in alias_map:
            canonical = alias_map[lower_col]
            if canonical not in existing_lower and canonical not in used_names:
                target = canonical
            elif lower_col != str(orig_col) and lower_col not in used_names:
                target = lower_col
            else:
                continue
        elif lower_col != str(orig_col) and lower_col not in used_names:
            target = lower_col
        else:
            continue

        if target != orig_col and target not in used_names:
            rename_dict[orig_col] = target
            renamed[orig_col] = target
            used_names.add(target)
            existing_lower.add(target)

    return df.rename(columns=rename_dict), renamed


def _check_numeric_coercion(
    df: pd.DataFrame,
    columns: list[str],
    dataset_label: str,
    errors: list[str],
    warnings: list[str],
) -> None:
    """Verify numeric columns do not contain widespread unparseable text."""
    for col in columns:
        if col not in df.columns:
            continue
        series = df[col]
        non_null = series.dropna()
        if non_null.empty:
            continue
        coerced = pd.to_numeric(non_null, errors="coerce")
        bad_count = int(coerced.isna().sum())
        if bad_count == len(non_null):
            errors.append(f"{dataset_label}: Column '{col}' contains no valid numeric values.")
        elif bad_count > 0:
            warnings.append(
                f"{dataset_label}: Column '{col}' has {bad_count} non-numeric value(s) that will be treated as missing."
            )


def validate_matches_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, ValidationResult]:
    """Normalize and validate matches.csv against canonical requirements."""
    errors: list[str] = []
    warnings: list[str] = []

    if raw_df is None or raw_df.empty or len(raw_df.columns) == 0:
        return pd.DataFrame(), ValidationResult(
            is_valid=False,
            errors=["matches.csv is empty or contains no columns."],
        )

    df, renamed = normalize_column_names(raw_df.copy(), MATCH_COLUMN_ALIASES)
    missing = [col for col in REQUIRED_MATCH_COLUMNS if col not in df.columns]
    if missing:
        errors.append(
            f"matches.csv is missing required column(s): {', '.join(missing)}."
        )
        return df, ValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings,
            renamed_columns=renamed,
            missing_columns=missing,
        )

    _check_numeric_coercion(df, ["id", "result_margin"], "matches.csv", errors, warnings)

    if "id" in df.columns:
        parsed_ids = pd.to_numeric(df["id"], errors="coerce").dropna()
        dup_count = int(parsed_ids.duplicated().sum())
        if dup_count > 0:
            errors.append(
                f"matches.csv contains {dup_count} duplicate match 'id' row(s)."
            )

    for col in ["season", "team1", "team2"]:
        null_count = int(df[col].isna().sum() + (df[col].astype(str).str.strip() == "").sum())
        if null_count > 0:
            warnings.append(
                f"matches.csv has {null_count} row(s) with missing '{col}'."
            )

    return df, ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        renamed_columns=renamed,
    )


def validate_deliveries_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, ValidationResult]:
    """Normalize and validate deliveries.csv against canonical requirements."""
    errors: list[str] = []
    warnings: list[str] = []

    if raw_df is None or raw_df.empty or len(raw_df.columns) == 0:
        return pd.DataFrame(), ValidationResult(
            is_valid=False,
            errors=["deliveries.csv is empty or contains no columns."],
        )

    df, renamed = normalize_column_names(raw_df.copy(), DELIVERY_COLUMN_ALIASES)
    missing = [col for col in REQUIRED_DELIVERY_COLUMNS if col not in df.columns]
    if missing:
        errors.append(
            f"deliveries.csv is missing required column(s): {', '.join(missing)}."
        )
        return df, ValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings,
            renamed_columns=renamed,
            missing_columns=missing,
        )

    _check_numeric_coercion(
        df,
        ["match_id", "inning", "over", "batsman_runs", "extra_runs", "total_runs"],
        "deliveries.csv",
        errors,
        warnings,
    )

    for col in ["batter", "bowler", "batting_team", "bowling_team"]:
        is_missing = df[col].isna() | (df[col].astype("string").str.strip() == "")
        missing_vals = int(is_missing.sum())
        if missing_vals == len(df):
            errors.append(f"deliveries.csv: Column '{col}' is completely empty.")
        elif missing_vals > 0:
            warnings.append(
                f"deliveries.csv has {missing_vals} row(s) with missing '{col}'."
            )

    return df, ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        renamed_columns=renamed,
    )


def validate_dataset_pair(
    matches_df: pd.DataFrame,
    deliveries_df: pd.DataFrame,
) -> ValidationResult:
    """Validate referential integrity between matches.csv and deliveries.csv."""
    errors: list[str] = []
    warnings: list[str] = []

    if matches_df.empty or deliveries_df.empty:
        return ValidationResult(
            is_valid=False,
            errors=["Both matches and deliveries datasets must be non-empty."],
        )

    match_ids = set(pd.to_numeric(matches_df["id"], errors="coerce").dropna().astype(int))
    delivery_match_ids = set(
        pd.to_numeric(deliveries_df["match_id"], errors="coerce").dropna().astype(int)
    )

    orphan_ids = delivery_match_ids - match_ids
    matched_ids = delivery_match_ids & match_ids

    if not matched_ids:
        errors.append(
            "No delivery 'match_id' values match any 'id' in matches.csv."
        )
    elif orphan_ids:
        warnings.append(
            f"{len(orphan_ids)} match_id(s) in deliveries.csv do not exist in matches.csv and will be excluded from season-joined views."
        )

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
