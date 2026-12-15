"""Module 7: Reports & Data Export."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import DEFAULT_PLAYER_A, DEFAULT_PLAYER_B, DEFAULT_TEAM
from modules.comparison import compare_players
from modules.player_analytics import get_all_players
from modules.statistics import (
    compute_batting_leaderboard,
    compute_bowling_leaderboard,
    filter_deliveries,
)
from modules.team_analytics import compute_team_season_table
from utils.helpers import df_to_csv_bytes, sanitize_filename_part
from utils.ui import (
    cached_all_teams_comparison,
    cached_player_directory,
    get_dataset_bundle,
    get_filter_options,
    preferred_default_list,
    preferred_index,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
)

render_page_header(
    "Reports & Data Export",
    "Download filtered, publication-ready analytical CSV reports for players, leaderboards, comparisons, and teams.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

opts = get_filter_options(bundle)

render_section_title("Report Filters")
f1, f2, f3, f4 = st.columns([1.4, 1.4, 1, 1])
with f1:
    sel_seasons = st.multiselect(
        "Season(s)",
        opts["seasons"],
        placeholder="All seasons (e.g., 2024)",
        key="rep_seasons",
    )
with f2:
    sel_teams = st.multiselect(
        "Team(s)",
        opts["teams"],
        default=preferred_default_list(opts["teams"], DEFAULT_TEAM),
        placeholder="All teams (e.g., Kolkata Knight Riders)",
        key="rep_teams",
    )
with f3:
    min_inn = st.number_input("Min Innings", min_value=1, max_value=100, value=1, key="rep_inn")
with f4:
    min_balls = st.number_input("Min Balls", min_value=1, max_value=2000, value=1, key="rep_balls")

season_tag = "_".join(sel_seasons[:3]) if sel_seasons else "all_seasons"
team_tag = "_".join(sel_teams[:2]) if sel_teams else "all_teams"
suffix = f"{sanitize_filename_part(season_tag)}_{sanitize_filename_part(team_tag)}"

filtered_bat_deliv = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    include_super_overs=False,
    team_role="batting",
)
filtered_bowl_deliv = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    include_super_overs=False,
    team_role="bowling",
)

player_dir_df = cached_player_directory(
    bundle.dataset_key,
    bundle.deliveries,
    tuple(sorted(sel_teams)),
    tuple(sorted(sel_seasons)),
)
bat_lb_df = compute_batting_leaderboard(filtered_bat_deliv, min_innings=int(min_inn), min_balls=int(min_balls))
bowl_lb_df = compute_bowling_leaderboard(filtered_bowl_deliv, min_innings=int(min_inn), min_balls=int(min_balls))
all_teams_df = cached_all_teams_comparison(
    bundle.dataset_key,
    bundle.matches,
    bundle.deliveries,
    tuple(sorted(sel_seasons)),
)
if sel_teams:
    all_teams_df = all_teams_df[all_teams_df["team"].isin(sel_teams)]

render_section_title("Player, Batting, Bowling & Team Reports")
r1, r2 = st.columns(2)
with r1:
    st.markdown("**1. Player Statistics Directory**")
    st.caption(f"{len(player_dir_df):,} player records matching current filters.")
    st.download_button(
        label="Download Player Statistics CSV",
        data=df_to_csv_bytes(player_dir_df),
        file_name=f"ipl_player_statistics_{suffix}.csv",
        mime="text/csv",
        disabled=player_dir_df.empty,
    )

    st.markdown("**2. Batting Leaderboard**")
    st.caption(f"{len(bat_lb_df):,} qualified batters.")
    st.download_button(
        label="Download Batting Leaderboard CSV",
        data=df_to_csv_bytes(bat_lb_df),
        file_name=f"ipl_batting_leaderboard_{suffix}.csv",
        mime="text/csv",
        disabled=bat_lb_df.empty,
    )

with r2:
    st.markdown("**3. Bowling Leaderboard**")
    st.caption(f"{len(bowl_lb_df):,} qualified bowlers.")
    st.download_button(
        label="Download Bowling Leaderboard CSV",
        data=df_to_csv_bytes(bowl_lb_df),
        file_name=f"ipl_bowling_leaderboard_{suffix}.csv",
        mime="text/csv",
        disabled=bowl_lb_df.empty,
    )

    st.markdown("**4. Team Statistics Summary**")
    st.caption(f"{len(all_teams_df):,} team summaries.")
    st.download_button(
        label="Download Team Statistics CSV",
        data=df_to_csv_bytes(all_teams_df),
        file_name=f"ipl_team_statistics_{suffix}.csv",
        mime="text/csv",
        disabled=all_teams_df.empty,
    )

# Selected Team Season-Wise Export
st.markdown("---")
st.markdown("**Season-Wise Breakdown for a Specific Team**")
exp_team = st.selectbox(
    "Select Team for Season Breakdown Export",
    opts["teams"],
    index=preferred_index(opts["teams"], DEFAULT_TEAM, fallback=0),
    key="rep_exp_team",
)
team_season_df = compute_team_season_table(
    bundle.matches,
    bundle.deliveries,
    exp_team,
    seasons=sel_seasons or None,
)
st.download_button(
    label=f"Download {exp_team} Season Stats CSV",
    data=df_to_csv_bytes(team_season_df),
    file_name=f"ipl_{sanitize_filename_part(exp_team)}_seasons_{sanitize_filename_part(season_tag)}.csv",
    mime="text/csv",
    disabled=team_season_df.empty,
)

# Player Comparison Export
render_section_title("Player Comparison Report")
players = get_all_players(bundle.deliveries)
if len(players) >= 2:
    pc1, pc2 = st.columns(2)
    with pc1:
        comp_a = st.selectbox(
            "Player A",
            players,
            index=preferred_index(players, DEFAULT_PLAYER_A, fallback=0),
            key="rep_comp_a",
        )
    with pc2:
        comp_b = st.selectbox(
            "Player B",
            players,
            index=preferred_index(players, DEFAULT_PLAYER_B, fallback=1),
            key="rep_comp_b",
        )

    if comp_a != comp_b:
        cmp_res = compare_players(
            bundle.deliveries,
            comp_a,
            comp_b,
            seasons=sel_seasons or None,
            teams=sel_teams or None,
        )
        bat_part = cmp_res["batting_table"][["Metric", comp_a, comp_b]].copy()
        bat_part.insert(0, "Category", "Batting")
        bowl_part = cmp_res["bowling_table"][["Metric", comp_a, comp_b]].copy()
        bowl_part.insert(0, "Category", "Bowling")
        cmp_export_df = pd.concat([bat_part, bowl_part], ignore_index=True)

        st.dataframe(cmp_export_df, use_container_width=True, hide_index=True, height=260)
        st.download_button(
            label="Download Player Comparison CSV",
            data=df_to_csv_bytes(cmp_export_df),
            file_name=f"ipl_comparison_{sanitize_filename_part(comp_a)}_vs_{sanitize_filename_part(comp_b)}_{suffix}.csv",
            mime="text/csv",
        )
    else:
        st.warning("Select two different players to generate a comparison export.")
