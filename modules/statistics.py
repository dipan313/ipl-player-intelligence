"""Vectorized ICC-compliant cricket statistical calculations."""

from __future__ import annotations

import numpy as np
import pandas as pd

from config.settings import T20_PHASES
from utils.helpers import format_best_bowling, format_overs


def filter_matches(
    matches: pd.DataFrame,
    seasons: list[str] | None = None,
    teams: list[str] | None = None,
    venues: list[str] | None = None,
) -> pd.DataFrame:
    """Apply consistent season, team, and venue filters to matches."""
    if matches.empty:
        return matches

    mask = pd.Series(True, index=matches.index)
    if seasons:
        mask &= matches["season"].isin(seasons)
    if teams:
        mask &= matches["team1"].isin(teams) | matches["team2"].isin(teams)
    if venues:
        mask &= matches["venue"].isin(venues)
    return matches.loc[mask].copy()


def filter_deliveries(
    deliveries: pd.DataFrame,
    seasons: list[str] | None = None,
    teams: list[str] | None = None,
    venues: list[str] | None = None,
    include_super_overs: bool = False,
    team_role: str = "match",
) -> pd.DataFrame:
    """Apply consistent season, team, venue, and super-over filters to deliveries.

    team_role:
      - 'match': delivery belongs to a match where batting_team OR bowling_team is in teams
      - 'batting': batting_team is in teams
      - 'bowling': bowling_team is in teams
    """
    if deliveries.empty:
        return deliveries

    mask = pd.Series(True, index=deliveries.index)
    if not include_super_overs and "is_super_over" in deliveries.columns:
        mask &= ~deliveries["is_super_over"]
    if seasons:
        mask &= deliveries["season"].isin(seasons)
    if venues:
        mask &= deliveries["venue"].isin(venues)
    if teams:
        if team_role == "batting":
            mask &= deliveries["batting_team"].isin(teams)
        elif team_role == "bowling":
            mask &= deliveries["bowling_team"].isin(teams)
        else:
            mask &= deliveries["batting_team"].isin(teams) | deliveries["bowling_team"].isin(teams)

    return deliveries.loc[mask].copy()


def compute_overview_kpis(matches: pd.DataFrame, deliveries: pd.DataFrame) -> dict[str, int]:
    """Calculate top-level IPL KPIs from the filtered datasets."""
    if matches.empty or deliveries.empty:
        return {
            "total_matches": int(matches["id"].nunique()) if not matches.empty else 0,
            "total_seasons": int(matches["season"].nunique()) if not matches.empty else 0,
            "total_teams": 0,
            "total_players": 0,
            "total_runs": 0,
            "total_wickets": 0,
        }

    teams = set(matches["team1"].dropna().unique()) | set(matches["team2"].dropna().unique())
    players = (
        set(deliveries["batter"].dropna().unique())
        | set(deliveries["bowler"].dropna().unique())
        | set(deliveries["non_striker"].dropna().unique())
    )

    wicket_col = "is_team_wicket" if "is_team_wicket" in deliveries.columns else "is_wicket"
    return {
        "total_matches": int(matches["id"].nunique()),
        "total_seasons": int(matches["season"].nunique()),
        "total_teams": len(teams),
        "total_players": len(players),
        "total_runs": int(deliveries["total_runs"].sum()),
        "total_wickets": int(deliveries[wicket_col].sum()),
    }


def compute_batting_innings(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Aggregate ball-by-ball deliveries into per-innings batting performances.

    Includes batters who faced deliveries as well as non-strikers dismissed
    without facing a ball (e.g. diamond ducks via run-out).
    """
    if deliveries.empty:
        return pd.DataFrame(
            columns=[
                "match_id",
                "inning",
                "season",
                "batting_team",
                "player",
                "runs",
                "balls_faced",
                "fours",
                "sixes",
                "dots",
                "dismissals",
                "not_out",
            ]
        )

    valid_bat = deliveries.loc[deliveries["batter"].notna() & deliveries["batting_team"].notna()]
    base = (
        valid_bat.groupby(["match_id", "inning", "batting_team", "batter"], dropna=True)
        .agg(
            season=("season", "first"),
            runs=("batsman_runs", "sum"),
            balls_faced=("is_ball_faced", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dots=("is_dot_batter", "sum"),
        )
        .reset_index()
        .rename(columns={"batter": "player"})
    )

    out_rows = deliveries.loc[
        deliveries["is_batter_out"]
        & deliveries["player_dismissed"].notna()
        & deliveries["batting_team"].notna()
    ]
    dismissals = (
        out_rows.groupby(
            ["match_id", "inning", "batting_team", "player_dismissed"],
            dropna=True,
        )
        .agg(
            season=("season", "first"),
            dismissals=("match_id", "size"),
        )
        .reset_index()
        .rename(columns={"player_dismissed": "player"})
    )

    innings_df = base.merge(
        dismissals,
        on=["match_id", "inning", "batting_team", "player"],
        how="outer",
    )
    innings_df["season"] = innings_df["season_x"].combine_first(innings_df["season_y"])
    innings_df = innings_df.drop(columns=["season_x", "season_y"])

    for col in ("runs", "balls_faced", "fours", "sixes", "dots", "dismissals"):
        innings_df[col] = innings_df[col].fillna(0).astype(int)

    innings_df["not_out"] = (innings_df["dismissals"] == 0).astype(int)
    return innings_df


def compute_batting_leaderboard(
    deliveries: pd.DataFrame,
    min_innings: int = 1,
    min_balls: int = 1,
) -> pd.DataFrame:
    """Compute qualified batting statistics per player using ICC rules."""
    innings_df = compute_batting_innings(deliveries)
    if innings_df.empty:
        return pd.DataFrame()

    innings_df["is_fifty"] = innings_df["runs"].between(50, 99, inclusive="both").astype(int)
    innings_df["is_hundred"] = (innings_df["runs"] >= 100).astype(int)
    innings_df["is_thirty_plus"] = (innings_df["runs"] >= 30).astype(int)

    # Sort so highest score picks the not-out innings if tied on runs
    sorted_inn = innings_df.sort_values(
        ["player", "runs", "not_out"], ascending=[True, False, False]
    )
    best_inn = sorted_inn.drop_duplicates("player")[["player", "runs", "not_out"]].rename(
        columns={"runs": "highest_score", "not_out": "highest_not_out"}
    )

    agg = (
        innings_df.groupby("player", as_index=False)
        .agg(
            innings=("match_id", "count"),
            not_outs=("not_out", "sum"),
            dismissals=("dismissals", "sum"),
            runs=("runs", "sum"),
            balls_faced=("balls_faced", "sum"),
            fours=("fours", "sum"),
            sixes=("sixes", "sum"),
            dots=("dots", "sum"),
            fifties=("is_fifty", "sum"),
            hundreds=("is_hundred", "sum"),
            thirty_plus=("is_thirty_plus", "sum"),
        )
        .merge(best_inn, on="player", how="left")
    )

    agg["batting_average"] = np.where(
        agg["dismissals"] > 0, agg["runs"] / agg["dismissals"], np.nan
    )
    agg["strike_rate"] = np.where(
        agg["balls_faced"] > 0, (agg["runs"] / agg["balls_faced"]) * 100.0, np.nan
    )
    agg["boundary_runs"] = agg["fours"] * 4 + agg["sixes"] * 6
    agg["boundary_pct"] = np.where(
        agg["runs"] > 0, (agg["boundary_runs"] / agg["runs"]) * 100.0, np.nan
    )
    agg["dot_ball_pct"] = np.where(
        agg["balls_faced"] > 0, (agg["dots"] / agg["balls_faced"]) * 100.0, np.nan
    )
    agg["highest_score_display"] = np.where(
        agg["highest_not_out"] == 1,
        agg["highest_score"].astype(str) + "*",
        agg["highest_score"].astype(str),
    )

    qualified = agg[
        (agg["innings"] >= min_innings) & (agg["balls_faced"] >= min_balls)
    ].copy()

    return qualified.sort_values(
        ["runs", "strike_rate"], ascending=[False, False]
    ).reset_index(drop=True)


def compute_bowling_innings(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Aggregate ball-by-ball deliveries into per-innings bowling performances."""
    if deliveries.empty:
        return pd.DataFrame(
            columns=[
                "match_id",
                "inning",
                "season",
                "bowling_team",
                "player",
                "legal_balls",
                "runs_conceded",
                "wickets",
                "dots",
                "fours_conceded",
                "sixes_conceded",
            ]
        )

    valid_bowl = deliveries.loc[deliveries["bowler"].notna() & deliveries["bowling_team"].notna()]
    return (
        valid_bowl.groupby(["match_id", "inning", "bowling_team", "bowler"], dropna=True)
        .agg(
            season=("season", "first"),
            legal_balls=("is_legal_ball", "sum"),
            runs_conceded=("bowler_runs_conceded", "sum"),
            wickets=("is_bowler_wicket", "sum"),
            dots=("is_dot_bowler", "sum"),
            fours_conceded=("is_four", "sum"),
            sixes_conceded=("is_six", "sum"),
        )
        .reset_index()
        .rename(columns={"bowler": "player"})
    )


def compute_bowling_leaderboard(
    deliveries: pd.DataFrame,
    min_innings: int = 1,
    min_balls: int = 1,
) -> pd.DataFrame:
    """Compute qualified bowling statistics per player using ICC rules."""
    innings_df = compute_bowling_innings(deliveries)
    if innings_df.empty:
        return pd.DataFrame()

    innings_df["is_4w"] = (innings_df["wickets"] == 4).astype(int)
    innings_df["is_5w"] = (innings_df["wickets"] >= 5).astype(int)

    # Best bowling figures: highest wickets, then fewest runs conceded
    best_figures = (
        innings_df.sort_values(
            ["player", "wickets", "runs_conceded"], ascending=[True, False, True]
        )
        .drop_duplicates("player")[["player", "wickets", "runs_conceded"]]
        .rename(columns={"wickets": "best_wickets", "runs_conceded": "best_runs"})
    )

    agg = (
        innings_df.groupby("player", as_index=False)
        .agg(
            innings=("match_id", "count"),
            legal_balls=("legal_balls", "sum"),
            runs_conceded=("runs_conceded", "sum"),
            wickets=("wickets", "sum"),
            dots=("dots", "sum"),
            fours_conceded=("fours_conceded", "sum"),
            sixes_conceded=("sixes_conceded", "sum"),
            four_wickets=("is_4w", "sum"),
            five_wickets=("is_5w", "sum"),
        )
        .merge(best_figures, on="player", how="left")
    )

    agg["overs"] = agg["legal_balls"].apply(format_overs)
    overs_decimal = agg["legal_balls"] / 6.0
    agg["economy_rate"] = np.where(
        agg["legal_balls"] > 0, agg["runs_conceded"] / overs_decimal, np.nan
    )
    agg["bowling_average"] = np.where(
        agg["wickets"] > 0, agg["runs_conceded"] / agg["wickets"], np.nan
    )
    agg["bowling_strike_rate"] = np.where(
        agg["wickets"] > 0, agg["legal_balls"] / agg["wickets"], np.nan
    )
    agg["dot_ball_pct"] = np.where(
        agg["legal_balls"] > 0, (agg["dots"] / agg["legal_balls"]) * 100.0, np.nan
    )
    agg["best_bowling"] = [
        format_best_bowling(w, r) for w, r in zip(agg["best_wickets"], agg["best_runs"])
    ]

    qualified = agg[
        (agg["innings"] >= min_innings) & (agg["legal_balls"] >= min_balls)
    ].copy()

    return qualified.sort_values(
        ["wickets", "economy_rate"], ascending=[False, True]
    ).reset_index(drop=True)


def compute_phase_splits(
    deliveries: pd.DataFrame,
    player_name: str,
    role: str = "batting",
) -> pd.DataFrame:
    """Compute Powerplay / Middle / Death phase splits for a batter or bowler."""
    phase_order = list(T20_PHASES.keys())
    if deliveries.empty:
        return pd.DataFrame()

    if role == "batting":
        sub = deliveries[
            (deliveries["batter"] == player_name)
            | ((deliveries["player_dismissed"] == player_name) & deliveries["is_batter_out"])
        ]
        if sub.empty:
            return pd.DataFrame()

        bat_rows = sub[sub["batter"] == player_name]
        bat_grouped = bat_rows.groupby("phase").agg(
            runs=("batsman_runs", "sum"),
            balls_faced=("is_ball_faced", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dots=("is_dot_batter", "sum"),
        )
        outs = sub[sub["is_batter_out"] & (sub["player_dismissed"] == player_name)].groupby("phase").size()

        df = pd.DataFrame({"phase": phase_order})
        df["runs"] = df["phase"].map(bat_grouped["runs"]).fillna(0).astype(int)
        df["balls_faced"] = df["phase"].map(bat_grouped["balls_faced"]).fillna(0).astype(int)
        df["dismissals"] = df["phase"].map(outs).fillna(0).astype(int)
        df["fours"] = df["phase"].map(bat_grouped["fours"]).fillna(0).astype(int)
        df["sixes"] = df["phase"].map(bat_grouped["sixes"]).fillna(0).astype(int)
        df["dots"] = df["phase"].map(bat_grouped["dots"]).fillna(0).astype(int)
        df["strike_rate"] = np.where(
            df["balls_faced"] > 0, (df["runs"] / df["balls_faced"]) * 100.0, np.nan
        )
        df["dot_ball_pct"] = np.where(
            df["balls_faced"] > 0, (df["dots"] / df["balls_faced"]) * 100.0, np.nan
        )
        return df

    sub = deliveries[deliveries["bowler"] == player_name]
    if sub.empty:
        return pd.DataFrame()

    grouped = sub.groupby("phase").agg(
        legal_balls=("is_legal_ball", "sum"),
        runs_conceded=("bowler_runs_conceded", "sum"),
        wickets=("is_bowler_wicket", "sum"),
        dots=("is_dot_bowler", "sum"),
    )
    df = pd.DataFrame({"phase": phase_order})
    df["legal_balls"] = df["phase"].map(grouped["legal_balls"]).fillna(0).astype(int)
    df["overs"] = df["legal_balls"].apply(format_overs)
    df["runs_conceded"] = df["phase"].map(grouped["runs_conceded"]).fillna(0).astype(int)
    df["wickets"] = df["phase"].map(grouped["wickets"]).fillna(0).astype(int)
    df["dots"] = df["phase"].map(grouped["dots"]).fillna(0).astype(int)
    df["economy_rate"] = np.where(
        df["legal_balls"] > 0, df["runs_conceded"] / (df["legal_balls"] / 6.0), np.nan
    )
    df["dot_ball_pct"] = np.where(
        df["legal_balls"] > 0, (df["dots"] / df["legal_balls"]) * 100.0, np.nan
    )
    return df
