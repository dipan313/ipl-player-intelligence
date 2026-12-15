"""Integration tests for player analytics, comparison, team analytics, and Streamlit pages."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from modules.comparison import compare_players
from modules.data_cleaner import clean_datasets
from modules.player_analytics import build_player_directory, get_player_profile
from modules.team_analytics import compute_team_season_table, compute_team_summary


def _build_fixture_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    matches = pd.DataFrame(
        [
            {
                "id": 1,
                "season": "2022",
                "date": "2022-04-01",
                "team1": "Alpha",
                "team2": "Beta",
                "winner": "Alpha",
                "venue": "Ground 1",
                "toss_winner": "Alpha",
                "toss_decision": "bat",
                "result": "runs",
                "result_margin": 12,
            },
            {
                "id": 2,
                "season": "2022",
                "date": "2022-04-05",
                "team1": "Alpha",
                "team2": "Beta",
                "winner": None,
                "venue": "Ground 1",
                "toss_winner": "Beta",
                "toss_decision": "field",
                "result": "no result",
                "result_margin": None,
            },
            {
                "id": 3,
                "season": "2023",
                "date": "2023-04-02",
                "team1": "Alpha",
                "team2": "Beta",
                "winner": "Beta",
                "venue": "Ground 2",
                "toss_winner": "Beta",
                "toss_decision": "bat",
                "result": "tie",
                "result_margin": None,
            },
        ]
    )

    deliveries = pd.DataFrame(
        [
            # Match 1: Pure Batter scores 40 off 20 vs Pure Bowler, gets bowled
            *[
                {
                    "match_id": 1,
                    "inning": 1,
                    "batting_team": "Alpha",
                    "bowling_team": "Beta",
                    "over": 1,
                    "batter": "Pure Batter",
                    "bowler": "Pure Bowler",
                    "non_striker": "Partner",
                    "batsman_runs": 2,
                    "extra_runs": 0,
                    "total_runs": 2,
                    "extras_type": None,
                    "is_wicket": 0,
                    "player_dismissed": None,
                    "dismissal_kind": None,
                }
                for _ in range(19)
            ],
            {
                "match_id": 1,
                "inning": 1,
                "batting_team": "Alpha",
                "bowling_team": "Beta",
                "over": 1,
                "batter": "Pure Batter",
                "bowler": "Pure Bowler",
                "non_striker": "Partner",
                "batsman_runs": 2,
                "extra_runs": 0,
                "total_runs": 2,
                "extras_type": None,
                "is_wicket": 1,
                "player_dismissed": "Pure Batter",
                "dismissal_kind": "bowled",
            },
            # Match 3: Pure Batter scores 10 off 5 in 2023
            *[
                {
                    "match_id": 3,
                    "inning": 1,
                    "batting_team": "Alpha",
                    "bowling_team": "Beta",
                    "over": 1,
                    "batter": "Pure Batter",
                    "bowler": "Pure Bowler",
                    "non_striker": "Partner",
                    "batsman_runs": 2,
                    "extra_runs": 0,
                    "total_runs": 2,
                    "extras_type": None,
                    "is_wicket": 0,
                    "player_dismissed": None,
                    "dismissal_kind": None,
                }
                for _ in range(5)
            ],
        ]
    )
    return clean_datasets(matches, deliveries)


def test_player_directory_search_and_profile_missing_discipline():
    _, clean_d = _build_fixture_data()
    directory = build_player_directory(clean_d, search_query="pure")
    assert set(directory["player"]) == {"Pure Batter", "Pure Bowler"}

    prof_bat = get_player_profile(clean_d, "Pure Batter")
    assert prof_bat["batting"]["runs"] == 50
    assert prof_bat["bowling"] is None  # Never bowled -> None, not 0

    prof_bowl = get_player_profile(clean_d, "Pure Bowler")
    assert prof_bowl["bowling"]["wickets"] == 1
    assert prof_bowl["batting"] is None


def test_player_comparison_shared_season_and_not_available():
    _, clean_d = _build_fixture_data()
    cmp = compare_players(clean_d, "Pure Batter", "Pure Bowler", seasons=["2022"])

    bat_tbl = cmp["batting_table"].set_index("Metric")
    assert bat_tbl.loc["Total Runs", "Pure Batter"] == "40"
    assert bat_tbl.loc["Total Runs", "Pure Bowler"] == "Not available"

    bowl_tbl = cmp["bowling_table"].set_index("Metric")
    assert bowl_tbl.loc["Total Wickets", "Pure Batter"] == "Not available"
    assert bowl_tbl.loc["Total Wickets", "Pure Bowler"] == "1"

    h2h = cmp["h2h_a_vs_b"]
    assert h2h["runs"] == 40
    assert h2h["dismissals"] == 1


def test_team_analytics_excludes_no_result_from_losses():
    clean_m, clean_d = _build_fixture_data()
    summary = compute_team_summary(clean_m, clean_d, "Alpha")

    # 3 total matches: 1 win (match 1), 1 no result (match 2), 1 tie lost to Beta (match 3)
    assert summary["total_matches"] == 3
    assert summary["wins"] == 1
    assert summary["losses"] == 1  # No result is NOT a loss!
    assert summary["no_results"] == 1
    assert summary["ties"] == 1
    assert summary["decided_matches"] == 2
    assert summary["win_pct"] == pytest.approx(50.0)
    assert summary["runs_scored"] == 50
    assert summary["highest_total"] == 40

    season_tbl = compute_team_season_table(clean_m, clean_d, "Alpha")
    assert len(season_tbl) == 2


def test_streamlit_pages_smoke_with_real_dataset():
    """Verify the multipage Streamlit app and every page run cleanly with the real dataset."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file("app.py", default_timeout=30)
    at.run()
    assert not at.exception

    page_files = [
        "pages/1_Overview.py",
        "pages/2_Player_Explorer.py",
        "pages/3_Player_Comparison.py",
        "pages/4_Batting_Analytics.py",
        "pages/5_Bowling_Analytics.py",
        "pages/6_Team_Analytics.py",
        "pages/7_Reports.py",
        "pages/8_Dataset_Information.py",
    ]
    for page_path in page_files:
        page_at = AppTest.from_file(page_path, default_timeout=30)
        page_at.run()
        assert not page_at.exception, f"{page_path} raised exception: {page_at.exception}"


def test_team_filter_excludes_opponent_stats_and_preserves_repeated_deliveries():
    matches = pd.DataFrame(
        [
            {
                "id": 1,
                "season": "2023",
                "date": "2023-04-01",
                "team1": "Alpha",
                "team2": "Beta",
                "winner": "Alpha",
                "venue": "Ground 1",
                "toss_winner": "Alpha",
                "toss_decision": "bat",
                "result": "runs",
                "result_margin": 10,
            }
        ]
    )
    # 10 identical 2-run balls by Star FOR Alpha, plus Star scoring 15 FOR Beta against Alpha,
    # plus NonStrikerOnly who never faced a ball or bowled.
    deliveries = pd.DataFrame(
        [
            *[
                {
                    "match_id": 1,
                    "inning": 1,
                    "batting_team": "Alpha",
                    "bowling_team": "Beta",
                    "over": 1,
                    "batter": "Star",
                    "bowler": "B1",
                    "non_striker": "NonStrikerOnly",
                    "batsman_runs": 2,
                    "extra_runs": 0,
                    "total_runs": 2,
                    "extras_type": None,
                    "is_wicket": 0,
                    "player_dismissed": None,
                    "dismissal_kind": None,
                }
                for _ in range(10)
            ],
            {
                "match_id": 1,
                "inning": 2,
                "batting_team": "Beta",
                "bowling_team": "Alpha",
                "over": 1,
                "batter": "Star",
                "bowler": "B2",
                "non_striker": "Partner",
                "batsman_runs": 6,
                "extra_runs": 0,
                "total_runs": 6,
                "extras_type": None,
                "is_wicket": 0,
                "player_dismissed": None,
                "dismissal_kind": None,
            },
        ]
    )
    _, clean_d = clean_datasets(matches, deliveries)

    # Non-striker-only player must appear in directory
    full_dir = build_player_directory(clean_d)
    assert "NonStrikerOnly" in set(full_dir["player"])

    # Filtering by team="Alpha" must include only Star's 20 runs FOR Alpha (not 6 FOR Beta)
    # and must NOT drop repeated identical deliveries in the same over.
    alpha_dir = build_player_directory(clean_d, teams=["Alpha"]).set_index("player")
    assert alpha_dir.loc["Star", "runs"] == 20
    assert alpha_dir.loc["Star", "teams"] == "Alpha"

    alpha_prof = get_player_profile(clean_d, "Star", teams=["Alpha"])
    assert alpha_prof["batting"]["runs"] == 20
    assert alpha_prof["batting"]["balls_faced"] == 10
    assert alpha_prof["basic"]["teams"] == ["Alpha"]

    cmp = compare_players(clean_d, "Star", "B1", teams=["Alpha"])
    assert cmp["profile_a"]["batting"]["runs"] == 20
    assert cmp["profile_a"]["batting"]["balls_faced"] == 10
    assert cmp["profile_b"]["bowling"] is None  # B1 bowled for Beta, not Alpha


def test_vectorized_all_teams_comparison_matches_individual_summaries():
    from modules.team_analytics import compute_all_teams_comparison

    clean_m, clean_d = _build_fixture_data()
    all_df = compute_all_teams_comparison(clean_m, clean_d).set_index("team")
    for team in ("Alpha", "Beta"):
        single = compute_team_summary(clean_m, clean_d, team)
        row = all_df.loc[team]
        assert int(row["total_matches"]) == single["total_matches"]
        assert int(row["wins"]) == single["wins"]
        assert int(row["losses"]) == single["losses"]
        assert int(row["ties"]) == single["ties"]
        assert int(row["no_results"]) == single["no_results"]
        assert int(row["runs_scored"]) == single["runs_scored"]
        assert int(row["wickets_taken"]) == single["wickets_taken"]


def test_style_plotly_fig_handles_pd_na_gracefully():
    import plotly.graph_objects as go
    from utils.ui import style_plotly_fig

    fig = go.Figure(
        go.Bar(x=[10, pd.NA, 25], y=["A", "B", "C"], orientation="h", textposition="outside")
    )
    styled = style_plotly_fig(fig, title="Test")
    assert styled.layout.xaxis.range[1] == pytest.approx(25 * 1.18)
