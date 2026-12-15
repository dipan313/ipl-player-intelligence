"""Unit tests for ICC-compliant cricket statistical calculations."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from modules.data_cleaner import clean_datasets
from modules.statistics import (
    compute_batting_leaderboard,
    compute_bowling_leaderboard,
    compute_overview_kpis,
    compute_phase_splits,
    filter_deliveries,
)
from utils.helpers import format_best_bowling, format_metric, format_overs


def _make_sample_matches() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": 101,
                "season": "2023",
                "date": "2023-04-01",
                "team1": "Team A",
                "team2": "Team B",
                "winner": "Team A",
                "venue": "Eden Gardens",
                "toss_winner": "Team A",
                "toss_decision": "bat",
                "result": "runs",
                "result_margin": 10,
            },
            {
                "id": 102,
                "season": "2023",
                "date": "2023-04-05",
                "team1": "Team A",
                "team2": "Team B",
                "winner": "Team A",
                "venue": "Wankhede",
                "toss_winner": "Team B",
                "toss_decision": "field",
                "result": "wickets",
                "result_margin": 5,
            },
        ]
    )


def _delivery(
    match_id: int,
    inning: int,
    over: int,
    batter: str,
    bowler: str,
    non_striker: str = "Partner",
    batsman_runs: int = 0,
    extra_runs: int = 0,
    extras_type: str | None = None,
    is_wicket: int = 0,
    player_dismissed: str | None = None,
    dismissal_kind: str | None = None,
    batting_team: str = "Team A",
    bowling_team: str = "Team B",
) -> dict:
    return {
        "match_id": match_id,
        "inning": inning,
        "batting_team": batting_team,
        "bowling_team": bowling_team,
        "over": over,
        "batter": batter,
        "bowler": bowler,
        "non_striker": non_striker,
        "batsman_runs": batsman_runs,
        "extra_runs": extra_runs,
        "total_runs": batsman_runs + extra_runs,
        "extras_type": extras_type,
        "is_wicket": is_wicket,
        "player_dismissed": player_dismissed,
        "dismissal_kind": dismissal_kind,
    }


def test_overs_notation_and_formatting():
    assert format_overs(0) == "0.0"
    assert format_overs(6) == "1.0"
    assert format_overs(24) == "4.0"
    assert format_overs(25) == "4.1"
    assert format_overs(29) == "4.5"
    assert format_overs(None) == "N/A"
    assert format_best_bowling(5, 14) == "5/14"
    assert format_metric(float("nan")) == "N/A"


def test_batting_stats_wides_noballs_and_icc_dismissals():
    matches = _make_sample_matches()
    deliveries = pd.DataFrame(
        [
            # Match 101: Batter X scores 4, 6, wide (not ball faced), noball+4 (ball faced!), then run out
            _delivery(101, 1, 1, "Batter X", "Bowler 1", batsman_runs=4),
            _delivery(101, 1, 1, "Batter X", "Bowler 1", batsman_runs=6),
            _delivery(101, 1, 1, "Batter X", "Bowler 1", batsman_runs=0, extra_runs=1, extras_type="wides"),
            _delivery(101, 1, 1, "Batter X", "Bowler 1", batsman_runs=4, extra_runs=1, extras_type="noballs"),
            _delivery(
                101,
                1,
                1,
                "Batter X",
                "Bowler 1",
                batsman_runs=0,
                is_wicket=1,
                player_dismissed="Batter X",
                dismissal_kind="run out",
            ),
            # Match 102: Batter X scores 50 off 25 balls and retires hurt (not out under ICC)
            *[_delivery(102, 1, 2, "Batter X", "Bowler 1", batsman_runs=2) for _ in range(25)],
            _delivery(
                102,
                1,
                3,
                "Batter X",
                "Bowler 1",
                batsman_runs=0,
                is_wicket=1,
                player_dismissed="Batter X",
                dismissal_kind="retired hurt",
            ),
            # Non-striker diamond duck: Batter Y dismissed without facing a ball
            _delivery(
                101,
                1,
                2,
                "Batter Z",
                "Bowler 1",
                non_striker="Batter Y",
                batsman_runs=0,
                is_wicket=1,
                player_dismissed="Batter Y",
                dismissal_kind="run out",
            ),
        ]
    )

    _, clean_d = clean_datasets(matches, deliveries)
    lb = compute_batting_leaderboard(clean_d, min_innings=1, min_balls=0).set_index("player")

    bx = lb.loc["Batter X"]
    # Match 101: 4 + 6 + 4 = 14 runs off 4 balls faced (wide excluded, noball included), 1 dismissal (run out)
    # Match 102: 50 runs off 26 balls faced (25 twos + 1 retired hurt ball), 0 dismissals (not out)
    assert bx["innings"] == 2
    assert bx["not_outs"] == 1
    assert bx["dismissals"] == 1
    assert bx["runs"] == 64
    assert bx["balls_faced"] == 30
    assert bx["fours"] == 2
    assert bx["sixes"] == 1
    assert bx["fifties"] == 1
    assert bx["hundreds"] == 0
    assert bx["highest_score"] == 50
    assert bx["highest_score_display"] == "50*"
    assert bx["batting_average"] == pytest.approx(64.0)
    assert bx["strike_rate"] == pytest.approx((64 / 30) * 100.0)

    # Batter Y had 0 balls faced but was dismissed -> 1 inning, 1 dismissal, avg 0.0
    by = lb.loc["Batter Y"]
    assert by["innings"] == 1
    assert by["dismissals"] == 1
    assert by["runs"] == 0
    assert by["batting_average"] == pytest.approx(0.0)

    # Batter Z faced 1 ball and never dismissed -> avg is NaN (N/A)
    bz = lb.loc["Batter Z"]
    assert bz["innings"] == 1
    assert bz["not_outs"] == 1
    assert math.isnan(bz["batting_average"])


def test_bowling_stats_extras_legal_balls_and_wickets():
    matches = _make_sample_matches()
    deliveries = pd.DataFrame(
        [
            # 6 legal balls + 1 wide + 1 noball
            # Legal balls: 0 (bowled), 1 (legbye - excluded from bowler runs), 4 (bat), 0 (bye - excluded), 0 (caught), 0 (run out - NOT bowler wicket)
            _delivery(101, 1, 1, "B1", "Pace Ace", is_wicket=1, player_dismissed="B1", dismissal_kind="bowled"),
            _delivery(101, 1, 1, "B2", "Pace Ace", extra_runs=4, extras_type="legbyes"),
            _delivery(101, 1, 1, "B2", "Pace Ace", batsman_runs=4),
            _delivery(101, 1, 1, "B2", "Pace Ace", extra_runs=2, extras_type="byes"),
            _delivery(101, 1, 1, "B2", "Pace Ace", is_wicket=1, player_dismissed="B2", dismissal_kind="caught"),
            _delivery(101, 1, 1, "B3", "Pace Ace", is_wicket=1, player_dismissed="B3", dismissal_kind="run out"),
            _delivery(101, 1, 1, "B4", "Pace Ace", extra_runs=1, extras_type="wides"),
            _delivery(101, 1, 1, "B4", "Pace Ace", batsman_runs=2, extra_runs=1, extras_type="noballs"),
            # Bowler Zero takes 0 wickets in 6 legal balls
            *[_delivery(102, 1, 1, "B1", "Zero Wkt", batsman_runs=1) for _ in range(6)],
        ]
    )

    _, clean_d = clean_datasets(matches, deliveries)
    lb = compute_bowling_leaderboard(clean_d, min_innings=1, min_balls=1).set_index("player")

    pace = lb.loc["Pace Ace"]
    # Legal balls = 6 (1.0 over)
    # Bowler runs conceded = 4 (bat) + 1 (wide) + 2 (bat on nb) + 1 (noball extra) = 8 (legbyes + byes excluded!)
    # Bowler wickets = 2 (bowled + caught; run out excluded!)
    assert pace["legal_balls"] == 6
    assert pace["overs"] == "1.0"
    assert pace["runs_conceded"] == 8
    assert pace["wickets"] == 2
    assert pace["economy_rate"] == pytest.approx(8.0)
    assert pace["bowling_average"] == pytest.approx(4.0)
    assert pace["bowling_strike_rate"] == pytest.approx(3.0)
    assert pace["best_bowling"] == "2/8"

    zw = lb.loc["Zero Wkt"]
    assert zw["wickets"] == 0
    assert math.isnan(zw["bowling_average"])
    assert math.isnan(zw["bowling_strike_rate"])


def test_granular_multi_extras_noball_plus_byes():
    matches = _make_sample_matches()
    deliveries = pd.DataFrame(
        [
            {
                **_delivery(101, 1, 1, "B1", "Bowler M", batsman_runs=0, extra_runs=5, extras_type="noballs"),
                "wides": 0,
                "noballs": 1,
                "byes": 4,
                "legbyes": 0,
                "penalty": 0,
            },
            {
                **_delivery(101, 1, 1, "B1", "Bowler M", batsman_runs=0, extra_runs=0),
                "wides": 0,
                "noballs": 0,
                "byes": 0,
                "legbyes": 0,
                "penalty": 0,
            },
        ]
    )
    _, clean_d = clean_datasets(matches, deliveries)
    lb = compute_bowling_leaderboard(clean_d, min_innings=1, min_balls=1).set_index("player")
    # Only the 1 noball run should be charged to Bowler M, NOT the 4 byes
    assert lb.loc["Bowler M", "runs_conceded"] == 1
    assert lb.loc["Bowler M", "legal_balls"] == 1


def test_super_over_exclusion_and_zero_indexed_overs():
    matches = _make_sample_matches()
    deliveries = pd.DataFrame(
        [
            # 0-indexed over 0 -> normalized to over 1 (Powerplay)
            _delivery(101, 1, 0, "Star", "B1", batsman_runs=6),
            # 0-indexed over 19 -> normalized to over 20 (Death)
            _delivery(101, 1, 19, "Star", "B1", batsman_runs=4),
            # Super over inning=3 -> excluded from regular career stats
            _delivery(101, 3, 0, "Star", "B1", batsman_runs=6),
        ]
    )
    _, clean_d = clean_datasets(matches, deliveries)
    reg = filter_deliveries(clean_d, include_super_overs=False)
    lb = compute_batting_leaderboard(reg, min_innings=1, min_balls=1).set_index("player")
    assert lb.loc["Star", "runs"] == 10

    phases = compute_phase_splits(reg, "Star", role="batting").set_index("phase")
    assert phases.loc["Powerplay (1-6)", "runs"] == 6
    assert phases.loc["Death (16-20)", "runs"] == 4

    kpis = compute_overview_kpis(matches.iloc[[0]], reg)
    assert kpis["total_runs"] == 10


def test_retired_hurt_excluded_from_team_and_overview_wickets():
    from modules.team_analytics import compute_all_teams_comparison, compute_team_summary

    matches = _make_sample_matches().iloc[[0]].copy()
    deliveries = pd.DataFrame(
        [
            _delivery(101, 1, 1, "B1", "Bowler 1", is_wicket=1, player_dismissed="B1", dismissal_kind="bowled"),
            _delivery(101, 1, 2, "B2", "Bowler 1", is_wicket=1, player_dismissed="B2", dismissal_kind="retired hurt"),
        ]
    )
    clean_m, clean_d = clean_datasets(matches, deliveries)
    kpis = compute_overview_kpis(clean_m, clean_d)
    assert kpis["total_wickets"] == 1

    summary = compute_team_summary(clean_m, clean_d, "Team B")
    assert summary["wickets_taken"] == 1

    all_teams = compute_all_teams_comparison(clean_m, clean_d).set_index("team")
    assert all_teams.loc["Team B", "wickets_taken"] == 1


def test_missing_season_does_not_drop_innings():
    from modules.statistics import compute_batting_innings, compute_bowling_innings

    matches = _make_sample_matches().iloc[[0]].copy()
    matches["season"] = pd.NA
    deliveries = pd.DataFrame([_delivery(101, 1, 1, "B1", "Bowler 1", batsman_runs=4)])
    _, clean_d = clean_datasets(matches, deliveries)

    bat_inn = compute_batting_innings(clean_d)
    bowl_inn = compute_bowling_innings(clean_d)
    assert len(bat_inn) == 1
    assert bat_inn.loc[0, "runs"] == 4
    assert len(bowl_inn) == 1
    assert bowl_inn.loc[0, "legal_balls"] == 1
