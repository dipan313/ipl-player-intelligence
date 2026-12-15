"""Player directory, search, career profiles, and season-wise analytics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from modules.statistics import (
    compute_batting_innings,
    compute_batting_leaderboard,
    compute_bowling_innings,
    compute_bowling_leaderboard,
    compute_phase_splits,
    filter_deliveries,
)
from utils.helpers import format_overs


def get_all_players(deliveries: pd.DataFrame) -> list[str]:
    """Return a sorted list of all unique player names in the deliveries dataset."""
    if deliveries.empty:
        return []
    players = (
        set(deliveries["batter"].dropna().unique())
        | set(deliveries["bowler"].dropna().unique())
        | set(deliveries["non_striker"].dropna().unique())
    )
    return sorted(players)


def _collect_player_metadata(
    df: pd.DataFrame,
    player_cols: list[str],
    team_col: str,
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Collect unique teams and seasons per player efficiently via deduplicated pairs."""
    team_map: dict[str, set[str]] = {}
    season_map: dict[str, set[str]] = {}
    if df.empty:
        return team_map, season_map

    for pcol in player_cols:
        sub_t = df[[pcol, team_col]].dropna().drop_duplicates()
        for player, team in zip(sub_t[pcol], sub_t[team_col]):
            team_map.setdefault(player, set()).add(str(team))

        sub_s = df[[pcol, "season"]].dropna().drop_duplicates()
        for player, season in zip(sub_s[pcol], sub_s["season"]):
            season_map.setdefault(player, set()).add(str(season))
    return team_map, season_map


def build_player_directory(
    deliveries: pd.DataFrame,
    search_query: str = "",
    teams: list[str] | None = None,
    seasons: list[str] | None = None,
) -> pd.DataFrame:
    """Build a searchable, filterable player directory with summary batting/bowling stats."""
    filtered = filter_deliveries(deliveries, seasons=seasons, include_super_overs=False)
    if filtered.empty:
        return pd.DataFrame()

    # Restrict each discipline strictly to appearances FOR the selected team(s)
    if teams:
        bat_df = filtered[filtered["batting_team"].isin(teams)]
        bowl_df = filtered[filtered["bowling_team"].isin(teams)]
    else:
        bat_df = filtered
        bowl_df = filtered

    bat_lb = compute_batting_leaderboard(bat_df, min_innings=1, min_balls=0)
    bowl_lb = compute_bowling_leaderboard(bowl_df, min_innings=1, min_balls=0)

    bat_teams, bat_seasons = _collect_player_metadata(
        bat_df, ["batter", "non_striker"], "batting_team"
    )
    bowl_teams, bowl_seasons = _collect_player_metadata(
        bowl_df, ["bowler"], "bowling_team"
    )

    all_names = sorted(set(bat_teams.keys()) | set(bowl_teams.keys()))

    if search_query.strip():
        q = search_query.strip().lower()
        all_names = [p for p in all_names if q in p.lower()]

    if not all_names:
        return pd.DataFrame()

    bat_map = bat_lb.set_index("player").to_dict("index") if not bat_lb.empty else {}
    bowl_map = bowl_lb.set_index("player").to_dict("index") if not bowl_lb.empty else {}

    rows = []
    for name in all_names:
        p_teams = sorted(bat_teams.get(name, set()) | bowl_teams.get(name, set()))
        p_seasons = sorted(bat_seasons.get(name, set()) | bowl_seasons.get(name, set()))
        b_info = bat_map.get(name)
        w_info = bowl_map.get(name)
        rows.append(
            {
                "player": name,
                "teams": ", ".join(p_teams),
                "seasons_count": len(p_seasons),
                "seasons": ", ".join(p_seasons),
                "batting_innings": int(b_info["innings"]) if b_info else 0,
                "runs": int(b_info["runs"]) if b_info else 0,
                "strike_rate": round(float(b_info["strike_rate"]), 2)
                if b_info and pd.notna(b_info["strike_rate"])
                else np.nan,
                "bowling_innings": int(w_info["innings"]) if w_info else 0,
                "wickets": int(w_info["wickets"]) if w_info else 0,
                "economy_rate": round(float(w_info["economy_rate"]), 2)
                if w_info and pd.notna(w_info["economy_rate"])
                else np.nan,
            }
        )

    return pd.DataFrame(rows).sort_values(["runs", "wickets"], ascending=[False, False]).reset_index(drop=True)


def get_player_profile(
    deliveries: pd.DataFrame,
    player_name: str,
    teams: list[str] | None = None,
) -> dict[str, Any]:
    """Build complete career + season-wise batting and bowling profile for one player.

    When `teams` is specified, batting stats reflect innings batted FOR `teams`
    and bowling stats reflect overs bowled FOR `teams`.
    """
    reg = filter_deliveries(deliveries, include_super_overs=False)
    bat_scope = reg[reg["batting_team"].isin(teams)] if teams else reg
    bowl_scope = reg[reg["bowling_team"].isin(teams)] if teams else reg

    bat_rows = bat_scope[
        (bat_scope["batter"] == player_name)
        | (bat_scope["non_striker"] == player_name)
        | (bat_scope["player_dismissed"] == player_name)
    ]
    bowl_rows = bowl_scope[bowl_scope["bowler"] == player_name]

    teams_represented = sorted(
        set(bat_rows["batting_team"].dropna().unique())
        | set(bowl_rows["bowling_team"].dropna().unique())
    )
    seasons_played = sorted(
        set(bat_rows["season"].dropna().unique()) | set(bowl_rows["season"].dropna().unique())
    )
    matches_played = int(
        len(set(bat_rows["match_id"].unique()) | set(bowl_rows["match_id"].unique()))
    )

    # Batting summary & season-wise breakdown
    player_bat_deliveries = bat_scope[
        (bat_scope["batter"] == player_name)
        | ((bat_scope["player_dismissed"] == player_name) & bat_scope["is_batter_out"])
    ]
    bat_lb = compute_batting_leaderboard(player_bat_deliveries, min_innings=1, min_balls=0)
    bat_match = bat_lb[bat_lb["player"] == player_name] if not bat_lb.empty else pd.DataFrame()
    batting_stats = bat_match.iloc[0].to_dict() if not bat_match.empty else None

    bat_innings = compute_batting_innings(player_bat_deliveries)
    bat_innings = bat_innings[bat_innings["player"] == player_name]
    if not bat_innings.empty:
        bat_innings["is_fifty"] = bat_innings["runs"].between(50, 99).astype(int)
        bat_innings["is_hundred"] = (bat_innings["runs"] >= 100).astype(int)
        season_batting = (
            bat_innings.groupby("season", as_index=False)
            .agg(
                innings=("match_id", "count"),
                not_outs=("not_out", "sum"),
                dismissals=("dismissals", "sum"),
                runs=("runs", "sum"),
                balls_faced=("balls_faced", "sum"),
                fours=("fours", "sum"),
                sixes=("sixes", "sum"),
                fifties=("is_fifty", "sum"),
                hundreds=("is_hundred", "sum"),
                highest_score=("runs", "max"),
            )
            .sort_values("season")
            .reset_index(drop=True)
        )
        season_batting["batting_average"] = np.where(
            season_batting["dismissals"] > 0,
            season_batting["runs"] / season_batting["dismissals"],
            np.nan,
        )
        season_batting["strike_rate"] = np.where(
            season_batting["balls_faced"] > 0,
            (season_batting["runs"] / season_batting["balls_faced"]) * 100.0,
            np.nan,
        )
    else:
        season_batting = pd.DataFrame()

    # Bowling summary & season-wise breakdown
    bowl_lb = compute_bowling_leaderboard(bowl_rows, min_innings=1, min_balls=0)
    bowl_match = bowl_lb[bowl_lb["player"] == player_name] if not bowl_lb.empty else pd.DataFrame()
    bowling_stats = bowl_match.iloc[0].to_dict() if not bowl_match.empty else None

    bowl_innings = compute_bowling_innings(bowl_rows)
    if not bowl_innings.empty:
        season_bowling = (
            bowl_innings.groupby("season", as_index=False)
            .agg(
                innings=("match_id", "count"),
                legal_balls=("legal_balls", "sum"),
                runs_conceded=("runs_conceded", "sum"),
                wickets=("wickets", "sum"),
                dots=("dots", "sum"),
            )
            .sort_values("season")
            .reset_index(drop=True)
        )
        season_bowling["overs"] = season_bowling["legal_balls"].apply(format_overs)
        season_bowling["economy_rate"] = np.where(
            season_bowling["legal_balls"] > 0,
            season_bowling["runs_conceded"] / (season_bowling["legal_balls"] / 6.0),
            np.nan,
        )
        season_bowling["bowling_average"] = np.where(
            season_bowling["wickets"] > 0,
            season_bowling["runs_conceded"] / season_bowling["wickets"],
            np.nan,
        )
        season_bowling["bowling_strike_rate"] = np.where(
            season_bowling["wickets"] > 0,
            season_bowling["legal_balls"] / season_bowling["wickets"],
            np.nan,
        )
    else:
        season_bowling = pd.DataFrame()

    return {
        "basic": {
            "name": player_name,
            "teams": teams_represented,
            "seasons": seasons_played,
            "matches_played": matches_played,
        },
        "batting": batting_stats,
        "bowling": bowling_stats,
        "season_batting": season_batting,
        "season_bowling": season_bowling,
        "batting_phases": compute_phase_splits(bat_scope, player_name, role="batting"),
        "bowling_phases": compute_phase_splits(bowl_scope, player_name, role="bowling"),
    }
