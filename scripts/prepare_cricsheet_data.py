"""Convert Cricsheet IPL CSV2 zip archive into canonical matches.csv and deliveries.csv.

Data source: https://cricsheet.org/downloads/ (ipl_male_csv2.zip)
License: Open Data Commons Attribution License (ODC-By)
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import pandas as pd

from config.settings import BATTER_NOT_OUT_DISMISSALS, SEASON_NORMALIZATION


def _parse_info_csv(raw_bytes: bytes) -> dict:
    """Parse a single Cricsheet *_info.csv file into a match summary dict."""
    meta: dict[str, list[str]] = {}
    reader = csv.reader(io.TextIOWrapper(io.BytesIO(raw_bytes), encoding="utf-8"))
    for row in reader:
        if len(row) >= 3 and row[0] == "info":
            meta.setdefault(row[1], []).append(row[2].strip())

    teams = meta.get("team", [])
    team1 = teams[0] if len(teams) > 0 else ""
    team2 = teams[1] if len(teams) > 1 else ""

    raw_season = meta.get("season", [""])[0]
    season = SEASON_NORMALIZATION.get(raw_season, raw_season)

    raw_date = meta.get("date", [""])[0].replace("/", "-")

    outcome = meta.get("outcome", [None])[0]
    winner = meta.get("winner", [None])[0]
    eliminator = meta.get("eliminator", [None])[0]
    winner_runs = meta.get("winner_runs", [None])[0]
    winner_wickets = meta.get("winner_wickets", [None])[0]

    if outcome == "tie":
        result = "tie"
        result_margin = None
        if not winner and eliminator:
            winner = eliminator
    elif outcome == "no result":
        result = "no result"
        result_margin = None
    elif winner_runs is not None:
        result = "runs"
        result_margin = int(winner_runs)
    elif winner_wickets is not None:
        result = "wickets"
        result_margin = int(winner_wickets)
    else:
        result = outcome or ""
        result_margin = None

    return {
        "id": int(meta["match_id"][0]),
        "season": season,
        "date": raw_date,
        "team1": team1,
        "team2": team2,
        "winner": winner,
        "venue": meta.get("venue", [""])[0],
        "toss_winner": meta.get("toss_winner", [""])[0],
        "toss_decision": meta.get("toss_decision", [""])[0],
        "result": result,
        "result_margin": result_margin,
        "city": meta.get("city", [""])[0],
        "player_of_match": meta.get("player_of_match", [None])[0],
        "eliminator": eliminator,
        "method": meta.get("method", [None])[0],
    }


def _derive_extras_type(df: pd.DataFrame) -> pd.Series:
    """Derive a primary extras_type label for canonical 15-column compatibility."""
    extras_cols = ["wides", "noballs", "byes", "legbyes", "penalty"]
    result = pd.Series(pd.NA, index=df.index, dtype="object")
    for col in reversed(extras_cols):
        if col in df.columns:
            mask = pd.to_numeric(df[col], errors="coerce").fillna(0) > 0
            result = result.where(~mask, col)
    return result


def convert_cricsheet_zip(zip_path: Path, output_dir: Path) -> tuple[Path, Path]:
    """Convert Cricsheet ipl_male_csv2.zip into data/matches.csv and data/deliveries.csv."""
    output_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        info_files = sorted(n for n in zf.namelist() if n.endswith("_info.csv"))
        match_rows = [_parse_info_csv(zf.read(name)) for name in info_files]
        matches_df = pd.DataFrame(match_rows).sort_values(["date", "id"]).reset_index(drop=True)

        raw_deliveries = pd.read_csv(zf.open("all_matches.csv"), low_memory=False)

        if "LICENSE.txt" in zf.namelist():
            (output_dir / "CRICSHEET_LICENSE.txt").write_bytes(zf.read("LICENSE.txt"))

    # Parse 1-indexed over from Cricsheet ball notation (e.g. '0.1' -> over 1)
    over_series = (
        pd.to_numeric(raw_deliveries["ball"].astype(str).str.split(".").str[0], errors="coerce")
        .fillna(0)
        .astype(int)
        + 1
    )

    extra_cols = ["wides", "noballs", "byes", "legbyes", "penalty"]
    for col in extra_cols:
        raw_deliveries[col] = (
            pd.to_numeric(raw_deliveries[col], errors="coerce").fillna(0).astype(int)
        )

    batsman_runs = pd.to_numeric(raw_deliveries["runs_off_bat"], errors="coerce").fillna(0).astype(int)
    extra_runs = pd.to_numeric(raw_deliveries["extras"], errors="coerce").fillna(0).astype(int)
    wicket_lower = raw_deliveries["wicket_type"].astype("string").str.strip().str.lower()
    is_real_wicket = raw_deliveries["wicket_type"].notna() & (~wicket_lower.isin(BATTER_NOT_OUT_DISMISSALS))

    deliveries_df = pd.DataFrame(
        {
            "match_id": pd.to_numeric(raw_deliveries["match_id"], errors="raise").astype(int),
            "inning": pd.to_numeric(raw_deliveries["innings"], errors="raise").astype(int),
            "batting_team": raw_deliveries["batting_team"],
            "bowling_team": raw_deliveries["bowling_team"],
            "over": over_series,
            "batter": raw_deliveries["striker"],
            "bowler": raw_deliveries["bowler"],
            "non_striker": raw_deliveries["non_striker"],
            "batsman_runs": batsman_runs,
            "extra_runs": extra_runs,
            "total_runs": batsman_runs + extra_runs,
            "extras_type": _derive_extras_type(raw_deliveries),
            "is_wicket": is_real_wicket.astype(int),
            "player_dismissed": raw_deliveries["player_dismissed"],
            "dismissal_kind": raw_deliveries["wicket_type"],
            "wides": raw_deliveries["wides"],
            "noballs": raw_deliveries["noballs"],
            "byes": raw_deliveries["byes"],
            "legbyes": raw_deliveries["legbyes"],
            "penalty": raw_deliveries["penalty"],
        }
    )

    matches_path = output_dir / "matches.csv"
    deliveries_path = output_dir / "deliveries.csv"
    matches_df.to_csv(matches_path, index=False)
    deliveries_df.to_csv(deliveries_path, index=False)
    return matches_path, deliveries_path


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python scripts/prepare_cricsheet_data.py <path_to_ipl_male_csv2.zip>")
        raise SystemExit(1)

    src = Path(sys.argv[1])
    out = Path(__file__).resolve().parent.parent / "data"
    m_path, d_path = convert_cricsheet_zip(src, out)
    print(f"Created {m_path} and {d_path}")
