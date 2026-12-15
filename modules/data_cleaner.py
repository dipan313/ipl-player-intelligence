"""Data cleaning, standardization, and cricket-rule feature enrichment."""

from __future__ import annotations

import numpy as np
import pandas as pd

from config.settings import (
    BATTER_NOT_OUT_DISMISSALS,
    BOWLER_WICKET_KINDS,
    GRANULAR_EXTRAS_COLUMNS,
    SEASON_NORMALIZATION,
    TEAM_REBRAND_ALIASES,
)
from utils.helpers import assign_phase


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Strip whitespace while preserving genuine missing values as pd.NA."""
    cleaned = series.astype("string").str.strip()
    return cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "NA": pd.NA})


def _normalize_season_series(series: pd.Series) -> pd.Series:
    """Standardize IPL season labels (e.g., '2007/08' -> '2008', 2016.0 -> '2016')."""
    text = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )
    return text.replace(SEASON_NORMALIZATION)


def _parse_wicket_flag(df: pd.DataFrame) -> pd.Series:
    """Normalize is_wicket into clean 0/1 integers."""
    raw = df["is_wicket"]
    if pd.api.types.is_bool_dtype(raw):
        return raw.fillna(False).astype(int)
    numeric = pd.to_numeric(raw, errors="coerce")
    if numeric.notna().any():
        return (numeric.fillna(0) > 0).astype(int)
    text = raw.astype("string").str.strip().str.lower()
    return text.isin({"true", "1", "yes", "y"}).astype(int)


def apply_team_rebrands(
    matches_df: pd.DataFrame,
    deliveries_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Optionally merge historical franchise name changes into current names."""
    m = matches_df.copy()
    d = deliveries_df.copy()
    for col in ("team1", "team2", "winner", "toss_winner"):
        if col in m.columns:
            m[col] = m[col].replace(TEAM_REBRAND_ALIASES)
    for col in ("batting_team", "bowling_team"):
        if col in d.columns:
            d[col] = d[col].replace(TEAM_REBRAND_ALIASES)
    return m, d


def clean_datasets(
    matches_df: pd.DataFrame,
    deliveries_df: pd.DataFrame,
    merge_rebrands: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean, type-cast, and enrich validated matches and deliveries DataFrames."""
    m = matches_df.copy()
    d = deliveries_df.copy()

    # --- Clean matches ---
    m["id"] = pd.to_numeric(m["id"], errors="coerce").astype("Int64")
    m = m.dropna(subset=["id"]).drop_duplicates(subset=["id"]).copy()
    m["id"] = m["id"].astype(int)

    m["season"] = _normalize_season_series(m["season"])
    m["date"] = pd.to_datetime(m["date"], errors="coerce")
    m["result_margin"] = pd.to_numeric(m["result_margin"], errors="coerce")

    for col in ("team1", "team2", "winner", "venue", "toss_winner", "toss_decision", "result"):
        if col in m.columns:
            m[col] = _clean_text_series(m[col])
    if "result" in m.columns:
        m["result"] = m["result"].str.lower()
    if "toss_decision" in m.columns:
        m["toss_decision"] = m["toss_decision"].str.lower()

    # --- Clean deliveries ---
    d["match_id"] = pd.to_numeric(d["match_id"], errors="coerce")
    d = d.dropna(subset=["match_id"]).copy()
    d["match_id"] = d["match_id"].astype(int)

    # Keep only deliveries referencing known matches
    valid_match_ids = set(m["id"].unique())
    d = d[d["match_id"].isin(valid_match_ids)].copy()

    for col in ("inning", "batsman_runs", "extra_runs", "total_runs"):
        d[col] = pd.to_numeric(d[col], errors="coerce").fillna(0).astype(int)

    # Parse overs before filling missing values so bad rows do not trigger 0-index shift
    over_num = pd.to_numeric(d["over"], errors="coerce")
    valid_overs = over_num.dropna()
    if not valid_overs.empty and valid_overs.min() == 0 and valid_overs.max() <= 19:
        over_num = over_num + 1
    d["over"] = over_num.fillna(0).astype(int)

    for col in (
        "batting_team",
        "bowling_team",
        "batter",
        "bowler",
        "non_striker",
        "extras_type",
        "player_dismissed",
        "dismissal_kind",
    ):
        d[col] = _clean_text_series(d[col])

    d["extras_type"] = d["extras_type"].str.lower()
    d["dismissal_kind"] = d["dismissal_kind"].str.lower()
    d["is_wicket"] = _parse_wicket_flag(d)

    if merge_rebrands:
        m, d = apply_team_rebrands(m, d)

    # --- Enrich deliveries with exact ICC cricket scoring flags ---
    has_granular_extras = all(col in d.columns for col in GRANULAR_EXTRAS_COLUMNS)
    if has_granular_extras:
        for col in GRANULAR_EXTRAS_COLUMNS:
            d[col] = pd.to_numeric(d[col], errors="coerce").fillna(0).astype(int)
        d["is_wide"] = d["wides"] > 0
        d["is_noball"] = d["noballs"] > 0
        d["bowler_runs_conceded"] = d["batsman_runs"] + d["wides"] + d["noballs"]
    else:
        extras_lower = d["extras_type"].fillna("")
        d["is_wide"] = extras_lower.isin({"wides", "wide"})
        d["is_noball"] = extras_lower.isin({"noballs", "noball", "no-ball", "no ball"})
        # When only single extras_type is available, wides and noballs are charged to bowler;
        # byes, legbyes, and penalty runs are excluded from bowler runs conceded.
        bowler_extra = np.where(d["is_wide"] | d["is_noball"], d["extra_runs"], 0)
        d["bowler_runs_conceded"] = d["batsman_runs"] + bowler_extra

    d["is_legal_ball"] = ~(d["is_wide"] | d["is_noball"])
    d["is_ball_faced"] = ~d["is_wide"]
    d["is_super_over"] = d["inning"] > 2

    dismissal_lower = d["dismissal_kind"].fillna("")
    has_dismissal = (d["is_wicket"] == 1) & d["player_dismissed"].notna()
    d["is_bowler_wicket"] = has_dismissal & dismissal_lower.isin(BOWLER_WICKET_KINDS)
    d["is_batter_out"] = has_dismissal & (~dismissal_lower.isin(BATTER_NOT_OUT_DISMISSALS))
    d["is_team_wicket"] = (d["is_wicket"] == 1) & (~dismissal_lower.isin(BATTER_NOT_OUT_DISMISSALS))

    d["is_four"] = d["batsman_runs"] == 4
    d["is_six"] = d["batsman_runs"] == 6
    d["is_dot_batter"] = d["is_ball_faced"] & (d["batsman_runs"] == 0)
    d["is_dot_bowler"] = d["is_legal_ball"] & (d["bowler_runs_conceded"] == 0)
    d["phase"] = assign_phase(d["over"])

    # Attach match metadata for fast, consistent filtering across modules
    match_meta = m[["id", "season", "date", "venue"]].rename(columns={"id": "match_id"})
    d = d.merge(match_meta, on="match_id", how="left")

    return m, d
