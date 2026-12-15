"""Team-level IPL performance, win/loss records, and season summaries."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from modules.statistics import filter_deliveries, filter_matches


def _classify_team_matches(matches: pd.DataFrame, team_name: str) -> pd.DataFrame:
    """Classify each match involving team_name into Win, Loss, Tie, or No Result.

    Abandoned / No Result matches are explicitly separated and never counted as losses.
    """
    team_matches = matches[
        (matches["team1"] == team_name) | (matches["team2"] == team_name)
    ].copy()
    if team_matches.empty:
        return team_matches

    result_col = team_matches["result"].fillna("").str.lower()
    winner_col = team_matches["winner"]

    is_no_result = ((result_col == "no result") | (winner_col.isna() & (result_col != "tie"))).fillna(False)
    is_tie = (result_col == "tie").fillna(False)
    is_win = (winner_col == team_name).fillna(False)
    is_loss = ((~is_no_result) & winner_col.notna() & (winner_col != team_name)).fillna(False)

    team_matches["is_win"] = is_win.astype(int)
    team_matches["is_loss"] = is_loss.astype(int)
    team_matches["is_tie"] = is_tie.astype(int)
    team_matches["is_no_result"] = is_no_result.astype(int)
    team_matches["is_decided"] = (~is_no_result).astype(int)
    return team_matches


def compute_team_summary(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    team_name: str,
    seasons: list[str] | None = None,
) -> dict[str, Any]:
    """Compute overall KPIs for a selected IPL team."""
    m_filtered = filter_matches(matches, seasons=seasons)
    d_filtered = filter_deliveries(deliveries, seasons=seasons, include_super_overs=False)

    tm = _classify_team_matches(m_filtered, team_name)
    total_matches = int(len(tm))
    wins = int(tm["is_win"].sum()) if total_matches else 0
    losses = int(tm["is_loss"].sum()) if total_matches else 0
    ties = int(tm["is_tie"].sum()) if total_matches else 0
    no_results = int(tm["is_no_result"].sum()) if total_matches else 0
    decided = int(tm["is_decided"].sum()) if total_matches else 0

    win_pct = (wins / decided * 100.0) if decided > 0 else np.nan

    bat_d = d_filtered[d_filtered["batting_team"] == team_name]
    bowl_d = d_filtered[d_filtered["bowling_team"] == team_name]

    runs_scored = int(bat_d["total_runs"].sum()) if not bat_d.empty else 0
    wicket_col = "is_team_wicket" if "is_team_wicket" in d_filtered.columns else "is_wicket"
    wickets_taken = int(bowl_d[wicket_col].sum()) if not bowl_d.empty else 0

    if not bat_d.empty:
        innings_totals = bat_d.groupby(["match_id", "inning"])["total_runs"].sum()
        highest_total = int(innings_totals.max()) if not innings_totals.empty else None
    else:
        highest_total = None

    return {
        "team": team_name,
        "total_matches": total_matches,
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "no_results": no_results,
        "decided_matches": decided,
        "win_pct": win_pct,
        "runs_scored": runs_scored,
        "wickets_taken": wickets_taken,
        "highest_total": highest_total,
    }


def compute_team_season_table(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    team_name: str,
    seasons: list[str] | None = None,
) -> pd.DataFrame:
    """Compute season-by-season performance metrics for a selected team."""
    m_filtered = filter_matches(matches, seasons=seasons)
    d_filtered = filter_deliveries(deliveries, seasons=seasons, include_super_overs=False)

    tm = _classify_team_matches(m_filtered, team_name)
    if tm.empty:
        return pd.DataFrame()

    season_m = (
        tm.groupby("season", as_index=False)
        .agg(
            matches=("id", "count"),
            wins=("is_win", "sum"),
            losses=("is_loss", "sum"),
            ties=("is_tie", "sum"),
            no_results=("is_no_result", "sum"),
            decided=("is_decided", "sum"),
        )
        .sort_values("season")
    )
    season_m["win_pct"] = np.where(
        season_m["decided"] > 0,
        (season_m["wins"] / season_m["decided"]) * 100.0,
        np.nan,
    )

    bat_d = d_filtered[d_filtered["batting_team"] == team_name]
    if not bat_d.empty:
        inn_totals = (
            bat_d.groupby(["season", "match_id", "inning"], as_index=False)["total_runs"]
            .sum()
        )
        season_runs = (
            inn_totals.groupby("season", as_index=False)
            .agg(runs_scored=("total_runs", "sum"), highest_total=("total_runs", "max"))
        )
    else:
        season_runs = pd.DataFrame(columns=["season", "runs_scored", "highest_total"])

    bowl_d = d_filtered[d_filtered["bowling_team"] == team_name]
    wicket_col = "is_team_wicket" if "is_team_wicket" in d_filtered.columns else "is_wicket"
    if not bowl_d.empty:
        season_wkts = (
            bowl_d.groupby("season", as_index=False)[wicket_col]
            .sum()
            .rename(columns={wicket_col: "wickets_taken"})
        )
    else:
        season_wkts = pd.DataFrame(columns=["season", "wickets_taken"])

    merged = (
        season_m.merge(season_runs, on="season", how="left")
        .merge(season_wkts, on="season", how="left")
        .sort_values("season")
        .reset_index(drop=True)
    )
    merged["runs_scored"] = pd.to_numeric(merged["runs_scored"], errors="coerce").fillna(0).astype(int)
    merged["wickets_taken"] = pd.to_numeric(merged["wickets_taken"], errors="coerce").fillna(0).astype(int)
    return merged


def compute_all_teams_comparison(
    matches: pd.DataFrame,
    deliveries: pd.DataFrame,
    seasons: list[str] | None = None,
) -> pd.DataFrame:
    """Compare all IPL teams across matches, wins, win %, runs scored, and wickets taken."""
    m_filtered = filter_matches(matches, seasons=seasons)
    if m_filtered.empty:
        return pd.DataFrame()

    d_filtered = filter_deliveries(deliveries, seasons=seasons, include_super_overs=False)
    wicket_col = "is_team_wicket" if "is_team_wicket" in d_filtered.columns else "is_wicket"

    result_col = m_filtered["result"].fillna("").str.lower()
    winner_col = m_filtered["winner"]
    is_no_result = ((result_col == "no result") | (winner_col.isna() & (result_col != "tie"))).fillna(False)
    is_tie = (result_col == "tie").fillna(False)
    is_decided = ~is_no_result

    side_frames = []
    for team_col in ("team1", "team2"):
        team_series = m_filtered[team_col]
        valid = team_series.notna()
        side_frames.append(
            pd.DataFrame(
                {
                    "team": team_series[valid],
                    "is_win": (winner_col[valid] == team_series[valid]).fillna(False).astype(int),
                    "is_loss": (
                        (~is_no_result[valid])
                        & winner_col[valid].notna()
                        & (winner_col[valid] != team_series[valid])
                    )
                    .fillna(False)
                    .astype(int),
                    "is_tie": is_tie[valid].astype(int),
                    "is_no_result": is_no_result[valid].astype(int),
                    "decided_matches": is_decided[valid].astype(int),
                }
            )
        )

    team_matches_df = pd.concat(side_frames, ignore_index=True)
    summary_df = (
        team_matches_df.groupby("team", as_index=False)
        .agg(
            total_matches=("team", "count"),
            wins=("is_win", "sum"),
            losses=("is_loss", "sum"),
            ties=("is_tie", "sum"),
            no_results=("is_no_result", "sum"),
            decided_matches=("decided_matches", "sum"),
        )
    )
    summary_df["win_pct"] = np.where(
        summary_df["decided_matches"] > 0,
        (summary_df["wins"] / summary_df["decided_matches"]) * 100.0,
        np.nan,
    )

    if not d_filtered.empty:
        bat_runs = (
            d_filtered.groupby("batting_team", as_index=False)["total_runs"]
            .sum()
            .rename(columns={"batting_team": "team", "total_runs": "runs_scored"})
        )
        inn_totals = (
            d_filtered.groupby(["batting_team", "match_id", "inning"], as_index=False)["total_runs"]
            .sum()
        )
        bat_high = (
            inn_totals.groupby("batting_team", as_index=False)["total_runs"]
            .max()
            .rename(columns={"batting_team": "team", "total_runs": "highest_total"})
        )
        bowl_wkts = (
            d_filtered.groupby("bowling_team", as_index=False)[wicket_col]
            .sum()
            .rename(columns={"bowling_team": "team", wicket_col: "wickets_taken"})
        )
        summary_df = (
            summary_df.merge(bat_runs, on="team", how="left")
            .merge(bowl_wkts, on="team", how="left")
            .merge(bat_high, on="team", how="left")
        )
    else:
        summary_df["runs_scored"] = 0
        summary_df["wickets_taken"] = 0
        summary_df["highest_total"] = np.nan

    summary_df["runs_scored"] = pd.to_numeric(summary_df["runs_scored"], errors="coerce").fillna(0).astype(int)
    summary_df["wickets_taken"] = pd.to_numeric(summary_df["wickets_taken"], errors="coerce").fillna(0).astype(int)

    return (
        summary_df[
            [
                "team",
                "total_matches",
                "wins",
                "losses",
                "ties",
                "no_results",
                "decided_matches",
                "win_pct",
                "runs_scored",
                "wickets_taken",
                "highest_total",
            ]
        ]
        .sort_values(["wins", "win_pct"], ascending=[False, False])
        .reset_index(drop=True)
    )
