"""Module 2: Player Explorer."""

from __future__ import annotations

import html

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import DEFAULT_PLAYER_A, DEFAULT_TEAM, THEME
from modules.player_analytics import get_player_profile
from modules.statistics import filter_deliveries
from utils.helpers import format_int, format_metric
from utils.ui import (
    cached_player_directory,
    get_dataset_bundle,
    get_filter_options,
    preferred_default_list,
    preferred_index,
    render_kpi_row,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
    style_plotly_fig,
)

render_page_header(
    "Player Explorer",
    "Search IPL cricketers, filter by team or season, and inspect complete career and season-wise profiles.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

opts = get_filter_options(bundle)

f1, f2, f3 = st.columns([2, 1.5, 1.5])
with f1:
    search_query = st.text_input(
        "Search Player by Name",
        placeholder="e.g., Narine, Russell, Gambhir, Varun...",
        key="pe_search",
    )
with f2:
    sel_teams = st.multiselect(
        "Filter by Team",
        opts["teams"],
        default=preferred_default_list(opts["teams"], DEFAULT_TEAM),
        placeholder="All teams (e.g., Kolkata Knight Riders)",
        key="pe_teams",
    )
with f3:
    sel_seasons = st.multiselect(
        "Filter by Season",
        opts["seasons"],
        placeholder="All seasons (e.g., 2024)",
        key="pe_seasons",
    )

base_directory_df = cached_player_directory(
    bundle.dataset_key,
    bundle.deliveries,
    tuple(sorted(sel_teams)),
    tuple(sorted(sel_seasons)),
)
if search_query.strip() and not base_directory_df.empty:
    q = search_query.strip().lower()
    directory_df = base_directory_df[
        base_directory_df["player"].str.lower().str.contains(q, regex=False, na=False)
    ].reset_index(drop=True)
else:
    directory_df = base_directory_df

if directory_df.empty:
    st.warning("No players match your search and filter criteria.")
    st.stop()

render_section_title(f"Player Directory ({len(directory_df):,} players)")
st.dataframe(
    directory_df.rename(
        columns={
            "player": "Player",
            "teams": "Teams",
            "seasons_count": "Seasons",
            "batting_innings": "Bat Inn",
            "runs": "Runs",
            "strike_rate": "Bat SR",
            "bowling_innings": "Bowl Inn",
            "wickets": "Wickets",
            "economy_rate": "Econ",
        }
    )[
        [
            "Player",
            "Teams",
            "Seasons",
            "Bat Inn",
            "Runs",
            "Bat SR",
            "Bowl Inn",
            "Wickets",
            "Econ",
        ]
    ],
    use_container_width=True,
    hide_index=True,
    height=260,
)

player_options = directory_df["player"].tolist()
selected_player = st.selectbox(
    "Select a Player for Detailed Profile",
    options=player_options,
    index=preferred_index(player_options, DEFAULT_PLAYER_A, fallback=0),
    key="pe_selected_player",
)

# Scope profile strictly to appearances FOR selected teams and seasons
scoped_deliveries = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    include_super_overs=False,
)

profile = get_player_profile(scoped_deliveries, selected_player, teams=sel_teams or None)
basic = profile["basic"]
bat = profile["batting"]
bowl = profile["bowling"]

render_section_title("Player Profile")
teams_text = ", ".join(basic["teams"]) if basic["teams"] else "Not available"
seasons_text = ", ".join(basic["seasons"]) if basic["seasons"] else "Not available"
st.markdown(
    f"""
    <div class="profile-banner">
        <div class="profile-name">{html.escape(str(basic['name']))}</div>
        <div class="profile-meta">
            <strong>Matches:</strong> {basic['matches_played']} &nbsp;|&nbsp;
            <strong>Teams:</strong> {html.escape(teams_text)} &nbsp;|&nbsp;
            <strong>Seasons ({len(basic['seasons'])}):</strong> {html.escape(seasons_text)}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Batting Statistics
render_section_title("Batting Career Summary")
if bat is None:
    st.info(f"Batting statistics are **Not available** for {selected_player} under the current filters.")
else:
    render_kpi_row(
        [
            {"label": "Total Runs", "value": format_int(bat["runs"]), "accent": "gold"},
            {"label": "Innings", "value": format_int(bat["innings"]), "accent": "blue"},
            {"label": "Not Outs", "value": format_int(bat["not_outs"]), "accent": "green"},
            {
                "label": "Batting Avg",
                "value": format_metric(bat["batting_average"], 2),
                "accent": "gold",
            },
            {
                "label": "Strike Rate",
                "value": format_metric(bat["strike_rate"], 2),
                "accent": "blue",
            },
            {
                "label": "Highest Score",
                "value": str(bat["highest_score_display"]),
                "accent": "green",
            },
        ]
    )
    st.write("")
    render_kpi_row(
        [
            {"label": "Fours (4s)", "value": format_int(bat["fours"]), "accent": "blue"},
            {"label": "Sixes (6s)", "value": format_int(bat["sixes"]), "accent": "gold"},
            {"label": "Fifties (50s)", "value": format_int(bat["fifties"]), "accent": "green"},
            {"label": "Hundreds (100s)", "value": format_int(bat["hundreds"]), "accent": "gold"},
            {
                "label": "Boundary Run %",
                "value": format_metric(bat["boundary_pct"], 1, "%"),
                "accent": "blue",
            },
            {
                "label": "Dot Ball %",
                "value": format_metric(bat["dot_ball_pct"], 1, "%"),
                "accent": "green",
            },
        ]
    )

# Bowling Statistics
render_section_title("Bowling Career Summary")
if bowl is None:
    st.info(f"Bowling statistics are **Not available** for {selected_player} under the current filters.")
else:
    render_kpi_row(
        [
            {"label": "Innings Bowled", "value": format_int(bowl["innings"]), "accent": "blue"},
            {
                "label": "Legal Balls (Overs)",
                "value": f"{format_int(bowl['legal_balls'])} ({bowl['overs']})",
                "accent": "gold",
            },
            {"label": "Runs Conceded", "value": format_int(bowl["runs_conceded"]), "accent": "green"},
            {"label": "Wickets", "value": format_int(bowl["wickets"]), "accent": "gold"},
            {
                "label": "Economy Rate",
                "value": format_metric(bowl["economy_rate"], 2),
                "accent": "blue",
            },
        ]
    )
    st.write("")
    render_kpi_row(
        [
            {
                "label": "Bowling Avg",
                "value": format_metric(bowl["bowling_average"], 2),
                "accent": "gold",
            },
            {
                "label": "Bowling Strike Rate",
                "value": format_metric(bowl["bowling_strike_rate"], 2),
                "accent": "blue",
            },
            {"label": "Best Bowling", "value": str(bowl["best_bowling"]), "accent": "green"},
            {"label": "4W / 5W Hauls", "value": f"{int(bowl['four_wickets'])} / {int(bowl['five_wickets'])}", "accent": "gold"},
            {
                "label": "Dot Ball %",
                "value": format_metric(bowl["dot_ball_pct"], 1, "%"),
                "accent": "blue",
            },
        ]
    )

# Performance Visualizations
render_section_title("Season-by-Season Performance Trends")
s_bat = profile["season_batting"]
s_bowl = profile["season_bowling"]

v1, v2 = st.columns(2)
with v1:
    if s_bat.empty:
        st.info("No season-wise batting data available.")
    else:
        fig_sr = go.Figure(
            go.Bar(
                x=s_bat["season"],
                y=s_bat["runs"],
                marker_color=THEME["primary_accent"],
                hovertemplate="Season %{x}<br>Runs: %{y}<extra></extra>",
            )
        )
        style_plotly_fig(
            fig_sr,
            title=f"{selected_player}: Runs Scored Per Season",
            x_title="Season",
            y_title="Runs",
        )
        st.plotly_chart(fig_sr, use_container_width=True)

with v2:
    if s_bowl.empty:
        st.info("No season-wise bowling data available.")
    else:
        fig_wk = go.Figure(
            go.Bar(
                x=s_bowl["season"],
                y=s_bowl["wickets"],
                marker_color=THEME["secondary_accent"],
                hovertemplate="Season %{x}<br>Wickets: %{y}<extra></extra>",
            )
        )
        style_plotly_fig(
            fig_wk,
            title=f"{selected_player}: Wickets Taken Per Season",
            x_title="Season",
            y_title="Wickets",
        )
        st.plotly_chart(fig_wk, use_container_width=True)

v3, v4 = st.columns(2)
with v3:
    if not s_bat.empty:
        fig_trend = go.Figure()
        fig_trend.add_trace(
            go.Scatter(
                x=s_bat["season"],
                y=s_bat["strike_rate"].round(2),
                mode="lines+markers",
                name="Strike Rate",
                line=dict(color=THEME["primary_accent"], width=3),
            )
        )
        fig_trend.add_trace(
            go.Scatter(
                x=s_bat["season"],
                y=s_bat["batting_average"].round(2),
                mode="lines+markers",
                name="Batting Avg",
                line=dict(color=THEME["success"], width=2, dash="dot"),
            )
        )
        style_plotly_fig(
            fig_trend,
            title=f"{selected_player}: Strike Rate & Average Across Seasons",
            x_title="Season",
            y_title="Value",
            show_legend=True,
        )
        st.plotly_chart(fig_trend, use_container_width=True)
    else:
        st.info("No batting trend chart available.")

with v4:
    if not s_bowl.empty:
        fig_econ = go.Figure(
            go.Scatter(
                x=s_bowl["season"],
                y=s_bowl["economy_rate"].round(2),
                mode="lines+markers",
                name="Economy Rate",
                line=dict(color=THEME["secondary_accent"], width=3),
            )
        )
        style_plotly_fig(
            fig_econ,
            title=f"{selected_player}: Economy Rate Across Seasons",
            x_title="Season",
            y_title="Economy Rate",
        )
        st.plotly_chart(fig_econ, use_container_width=True)
    else:
        st.info("No bowling economy trend chart available.")

# Phase-wise breakdown (Value-add scouting view)
bat_phases = profile["batting_phases"]
bowl_phases = profile["bowling_phases"]
has_bat_phases = not bat_phases.empty and bat_phases["balls_faced"].sum() > 0
has_bowl_phases = not bowl_phases.empty and bowl_phases["legal_balls"].sum() > 0
if has_bat_phases or has_bowl_phases:
    render_section_title("T20 Phase Breakdown (Powerplay / Middle / Death)")
    p1, p2 = st.columns(2)
    with p1:
        if not bat_phases.empty and bat_phases["balls_faced"].sum() > 0:
            fig_bp = px.bar(
                bat_phases,
                x="phase",
                y="strike_rate",
                text=bat_phases["runs"].apply(lambda r: f"{r} runs"),
                color_discrete_sequence=[THEME["primary_accent"]],
            )
            fig_bp.update_traces(textposition="outside")
            style_plotly_fig(
                fig_bp,
                title="Batting Strike Rate by Match Phase",
                x_title="Phase",
                y_title="Strike Rate",
                height=340,
            )
            st.plotly_chart(fig_bp, use_container_width=True)
        else:
            st.info("No phase batting data available.")
    with p2:
        if not bowl_phases.empty and bowl_phases["legal_balls"].sum() > 0:
            fig_wp = px.bar(
                bowl_phases,
                x="phase",
                y="economy_rate",
                text=bowl_phases["wickets"].apply(lambda w: f"{w} wkts"),
                color_discrete_sequence=[THEME["secondary_accent"]],
            )
            fig_wp.update_traces(textposition="outside")
            style_plotly_fig(
                fig_wp,
                title="Bowling Economy Rate by Match Phase",
                x_title="Phase",
                y_title="Economy Rate",
                height=340,
            )
            st.plotly_chart(fig_wp, use_container_width=True)
        else:
            st.info("No phase bowling data available.")
