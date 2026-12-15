"""Side-by-side player comparison, radar percentiles, and head-to-head matchups."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from modules.player_analytics import get_player_profile
from modules.statistics import (
    compute_batting_leaderboard,
    filter_deliveries,
)
from utils.helpers import format_int, format_metric


def compute_head_to_head(
    deliveries: pd.DataFrame,
    batter_name: str,
    bowler_name: str,
) -> dict[str, Any] | None:
    """Compute historical batter-vs-bowler matchup statistics."""
    sub = deliveries[
        (deliveries["batter"] == batter_name) & (deliveries["bowler"] == bowler_name)
    ]
    if sub.empty:
        return None

    balls = int(sub["is_ball_faced"].sum())
    runs = int(sub["batsman_runs"].sum())
    dismissals = int(
        (sub["is_bowler_wicket"] & (sub["player_dismissed"] == batter_name)).sum()
    )
    fours = int(sub["is_four"].sum())
    sixes = int(sub["is_six"].sum())
    dots = int(sub["is_dot_batter"].sum())

    return {
        "batter": batter_name,
        "bowler": bowler_name,
        "balls": balls,
        "runs": runs,
        "dismissals": dismissals,
        "strike_rate": (runs / balls * 100.0) if balls > 0 else np.nan,
        "average": (runs / dismissals) if dismissals > 0 else np.nan,
        "dot_ball_pct": (dots / balls * 100.0) if balls > 0 else np.nan,
        "fours": fours,
        "sixes": sixes,
    }


def _percentile_rank(series: pd.Series, value: float | None) -> float:
    """Return 0-100 percentile rank of value within a reference distribution."""
    if value is None or pd.isna(value) or series.dropna().empty:
        return 0.0
    valid = series.dropna()
    return float((valid <= value).mean() * 100.0)


def build_batting_radar_data(
    filtered_deliveries: pd.DataFrame,
    stats_a: dict[str, Any] | None,
    stats_b: dict[str, Any] | None,
    player_a: str,
    player_b: str,
) -> pd.DataFrame:
    """Prepare percentile-normalized radar chart data for comparable batting metrics."""
    metrics = [
        ("Runs", "runs"),
        ("Average", "batting_average"),
        ("Strike Rate", "strike_rate"),
        ("Boundary %", "boundary_pct"),
        ("50+ Scores", "fifties"),
        ("Sixes", "sixes"),
    ]
    ref_lb = compute_batting_leaderboard(filtered_deliveries, min_innings=3, min_balls=30)
    if ref_lb.empty:
        ref_lb = compute_batting_leaderboard(filtered_deliveries, min_innings=1, min_balls=1)

    rows = []
    for label, key in metrics:
        ref_col = ref_lb[key] if key in ref_lb.columns else pd.Series(dtype=float)
        val_a = stats_a.get(key) if stats_a else None
        val_b = stats_b.get(key) if stats_b else None
        rows.append(
            {
                "metric": label,
                f"{player_a}_raw": val_a,
                f"{player_b}_raw": val_b,
                f"{player_a}_pct": _percentile_rank(ref_col, val_a),
                f"{player_b}_pct": _percentile_rank(ref_col, val_b),
            }
        )
    return pd.DataFrame(rows)


def compare_players(
    deliveries: pd.DataFrame,
    player_a: str,
    player_b: str,
    seasons: list[str] | None = None,
    teams: list[str] | None = None,
) -> dict[str, Any]:
    """Compare two players over the exact same season and team filter window."""
    filtered = filter_deliveries(
        deliveries,
        seasons=seasons,
        teams=teams,
        include_super_overs=False,
        team_role="match",
    )

    # When team filter is specified, scope each player's profile to appearances FOR that team
    # without calling drop_duplicates() (which would drop repeated identical deliveries).
    prof_a = get_player_profile(filtered, player_a, teams=teams)
    prof_b = get_player_profile(filtered, player_b, teams=teams)
    radar_ref_df = filtered[filtered["batting_team"].isin(teams)] if teams else filtered

    bat_a = prof_a["batting"]
    bat_b = prof_b["batting"]
    bowl_a = prof_a["bowling"]
    bowl_b = prof_b["bowling"]

    batting_rows = [
        ("Innings Batted", "innings", "int"),
        ("Not Outs", "not_outs", "int"),
        ("Total Runs", "runs", "int"),
        ("Balls Faced", "balls_faced", "int"),
        ("Batting Average", "batting_average", "float"),
        ("Strike Rate", "strike_rate", "float"),
        ("Highest Score", "highest_score_display", "str"),
        ("Fours", "fours", "int"),
        ("Sixes", "sixes", "int"),
        ("Fifties (50-99)", "fifties", "int"),
        ("Hundreds (100+)", "hundreds", "int"),
        ("Boundary Run %", "boundary_pct", "pct"),
    ]

    bowling_rows = [
        ("Innings Bowled", "innings", "int"),
        ("Overs Bowled", "overs", "str"),
        ("Runs Conceded", "runs_conceded", "int"),
        ("Total Wickets", "wickets", "int"),
        ("Bowling Average", "bowling_average", "float"),
        ("Economy Rate", "economy_rate", "float"),
        ("Bowling Strike Rate", "bowling_strike_rate", "float"),
        ("Best Bowling", "best_bowling", "str"),
        ("4-Wicket Hauls", "four_wickets", "int"),
        ("5-Wicket Hauls", "five_wickets", "int"),
        ("Dot Ball %", "dot_ball_pct", "pct"),
    ]

    def _format_table(rows_spec: list[tuple[str, str, str]], d_a: dict | None, d_b: dict | None) -> pd.DataFrame:
        table = []
        for label, key, kind in rows_spec:
            raw_a = d_a.get(key) if d_a else None
            raw_b = d_b.get(key) if d_b else None
            table.append(
                {
                    "Metric": label,
                    player_a: _fmt_cell(raw_a, kind, has_section=d_a is not None),
                    player_b: _fmt_cell(raw_b, kind, has_section=d_b is not None),
                    f"{player_a}_num": raw_a if isinstance(raw_a, (int, float, np.number)) else np.nan,
                    f"{player_b}_num": raw_b if isinstance(raw_b, (int, float, np.number)) else np.nan,
                }
            )
        return pd.DataFrame(table)

    return {
        "player_a": player_a,
        "player_b": player_b,
        "profile_a": prof_a,
        "profile_b": prof_b,
        "batting_table": _format_table(batting_rows, bat_a, bat_b),
        "bowling_table": _format_table(bowling_rows, bowl_a, bowl_b),
        "radar_df": build_batting_radar_data(radar_ref_df, bat_a, bat_b, player_a, player_b),
        "h2h_a_vs_b": compute_head_to_head(filtered, player_a, player_b),
        "h2h_b_vs_a": compute_head_to_head(filtered, player_b, player_a),
    }


def _fmt_cell(value: Any, kind: str, has_section: bool) -> str:
    """Format comparison cell, explicitly showing 'Not available' when discipline data is absent."""
    if not has_section or value is None or pd.isna(value):
        return "Not available"
    if kind == "int":
        return format_int(value, na_text="Not available")
    if kind == "float":
        return format_metric(value, decimals=2, na_text="Not available")
    if kind == "pct":
        return format_metric(value, decimals=1, suffix="%", na_text="Not available")
    return str(value)
