"""Unit tests for dataset normalization, validation, and error handling."""

from __future__ import annotations

import io

import pandas as pd

from modules.data_loader import load_and_prepare_datasets, validate_uploaded_csv_name
from utils.validators import (
    normalize_column_names,
    validate_dataset_pair,
    validate_deliveries_df,
    validate_matches_df,
)
from config.settings import DELIVERY_COLUMN_ALIASES


def _valid_matches() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": 1,
                "season": "2023",
                "date": "2023-04-01",
                "team1": "CSK",
                "team2": "GT",
                "winner": "GT",
                "venue": "Ahmedabad",
                "toss_winner": "GT",
                "toss_decision": "field",
                "result": "wickets",
                "result_margin": 5,
            }
        ]
    )


def _valid_deliveries() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "match_id": 1,
                "inning": 1,
                "batting_team": "CSK",
                "bowling_team": "GT",
                "over": 1,
                "batter": "R Gaikwad",
                "bowler": "M Shami",
                "non_striker": "D Conway",
                "batsman_runs": 4,
                "extra_runs": 0,
                "total_runs": 4,
                "extras_type": None,
                "is_wicket": 0,
                "player_dismissed": None,
                "dismissal_kind": None,
            }
        ]
    )


def test_column_alias_normalization():
    df = pd.DataFrame(
        columns=[
            "id",
            "innings",
            "batting_team",
            "bowling_team",
            "over",
            "batsman",
            "bowler",
            "non_striker",
            "runs_off_bat",
            "extras",
            "total_runs",
            "extra_type",
            "is_wicket",
            "player_dismissed",
            "wicket_type",
        ]
    )
    norm, renamed = normalize_column_names(df, DELIVERY_COLUMN_ALIASES)
    assert "match_id" in norm.columns
    assert "inning" in norm.columns
    assert "batter" in norm.columns
    assert "batsman_runs" in norm.columns
    assert "extra_runs" in norm.columns
    assert "dismissal_kind" in norm.columns
    assert renamed["batsman"] == "batter"


def test_missing_columns_and_empty_datasets():
    empty_df = pd.DataFrame()
    _, m_res = validate_matches_df(empty_df)
    assert not m_res.is_valid
    assert "empty" in m_res.errors[0].lower()

    bad_matches = pd.DataFrame([{"id": 1, "season": "2023"}])
    _, m_res2 = validate_matches_df(bad_matches)
    assert not m_res2.is_valid
    assert "team1" in m_res2.missing_columns

    bad_deliv = pd.DataFrame([{"match_id": 1}])
    _, d_res = validate_deliveries_df(bad_deliv)
    assert not d_res.is_valid
    assert "batter" in d_res.missing_columns


def test_duplicate_match_ids_and_invalid_numeric_values():
    m = pd.concat([_valid_matches(), _valid_matches()], ignore_index=True)
    _, m_res = validate_matches_df(m)
    assert not m_res.is_valid
    assert any("duplicate" in e.lower() for e in m_res.errors)

    d = _valid_deliveries()
    d["batsman_runs"] = "not_a_number"
    _, d_res = validate_deliveries_df(d)
    assert not d_res.is_valid
    assert any("numeric" in e.lower() for e in d_res.errors)


def test_missing_player_names_and_invalid_match_references():
    m = _valid_matches()
    d = _valid_deliveries()
    d["batter"] = None
    _, d_res = validate_deliveries_df(d)
    assert not d_res.is_valid
    assert any("batter" in e.lower() for e in d_res.errors)

    d2 = _valid_deliveries()
    d2["match_id"] = 9999
    pair_res = validate_dataset_pair(m, d2)
    assert not pair_res.is_valid
    assert any("match_id" in e for e in pair_res.errors)


def test_invalid_csv_bytes_and_upload_extension_security():
    assert validate_uploaded_csv_name("matches.csv") is True
    assert validate_uploaded_csv_name("script.exe") is False

    bad_bytes = io.BytesIO(b"\xff\xfe\x00\x00invalid_utf8")
    good_csv = io.BytesIO(_valid_deliveries().to_csv(index=False).encode("utf-8"))
    bundle = load_and_prepare_datasets(matches_source=bad_bytes, deliveries_source=good_csv)
    assert not bundle.is_loaded
    assert len(bundle.errors) > 0


def test_column_case_collision_and_blank_delivery_strings():
    df_dup = pd.DataFrame(columns=["batter", "Batter", "bowler"])
    norm, _ = normalize_column_names(df_dup, DELIVERY_COLUMN_ALIASES)
    assert list(norm.columns) == ["batter", "Batter", "bowler"]
    assert norm.columns.is_unique

    # Mixed string/int duplicate match IDs must be caught
    m = pd.concat([_valid_matches(), _valid_matches()], ignore_index=True)
    m["id"] = ["1", 1]
    _, m_res = validate_matches_df(m)
    assert not m_res.is_valid
    assert any("duplicate" in e.lower() for e in m_res.errors)

    # Whitespace-only batter must be flagged
    d = _valid_deliveries()
    d["batter"] = "   "
    _, d_res = validate_deliveries_df(d)
    assert not d_res.is_valid
    assert any("batter" in e.lower() for e in d_res.errors)


def test_bad_over_does_not_shift_valid_overs():
    from modules.data_cleaner import clean_datasets

    m = _valid_matches()
    d = pd.concat([_valid_deliveries(), _valid_deliveries()], ignore_index=True)
    d["over"] = d["over"].astype(object)
    d.loc[0, "over"] = "invalid_over"
    d.loc[1, "over"] = 20
    _, clean_d = clean_datasets(m, d)
    assert clean_d["over"].max() == 20
    assert clean_d.loc[1, "over"] == 20
