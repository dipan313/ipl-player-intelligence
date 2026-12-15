"""Module 1: Overview Dashboard."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import THEME
from modules.statistics import (
    compute_batting_leaderboard,
    compute_bowling_leaderboard,
    compute_overview_kpis,
    filter_deliveries,
    filter_matches,
)
from utils.ui import (
    get_dataset_bundle,
    get_filter_options,
    render_kpi_row,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
    style_plotly_fig,
)

render_page_header(
    "IPL Overview Dashboard",
    "League-wide historical summary across seasons, teams, venues, and top performers.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

opts = get_filter_options(bundle)

with st.container():
    f1, f2, f3 = st.columns(3)
    with f1:
        sel_seasons = st.multiselect(
            "Season",
            opts["seasons"],
            placeholder="All seasons (e.g., 2024)",
            key="ov_seasons",
        )
    with f2:
        sel_teams = st.multiselect(
            "Team",
            opts["teams"],
            placeholder="All teams (e.g., Kolkata Knight Riders)",
            key="ov_teams",
        )
    with f3:
        sel_venues = st.multiselect(
            "Venue",
            opts["venues"],
            placeholder="All venues (e.g., Eden Gardens, Kolkata)",
            key="ov_venues",
        )

filtered_matches = filter_matches(
    bundle.matches,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    venues=sel_venues or None,
)
filtered_deliveries = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    venues=sel_venues or None,
    include_super_overs=False,
    team_role="match",
)

if filtered_matches.empty or filtered_deliveries.empty:
    st.warning("No IPL matches or deliveries match the selected filters.")
    st.stop()

kpis = compute_overview_kpis(filtered_matches, filtered_deliveries)

render_section_title("League KPIs")
render_kpi_row(
    [
        {"label": "Total Matches", "value": f"{kpis['total_matches']:,}", "accent": "gold"},
        {"label": "Total Seasons", "value": f"{kpis['total_seasons']:,}", "accent": "blue"},
        {"label": "Total Teams", "value": f"{kpis['total_teams']:,}", "accent": "green"},
        {"label": "Total Players", "value": f"{kpis['total_players']:,}", "accent": "gold"},
        {"label": "Total Runs", "value": f"{kpis['total_runs']:,}", "accent": "blue"},
        {"label": "Total Wickets", "value": f"{kpis['total_wickets']:,}", "accent": "green"},
    ]
)

render_section_title("Historical Trends & Top Performers")

# Chart 1: Runs Scored Across Seasons & Chart 5: Matches Played Per Season
c1, c2 = st.columns(2)
with c1:
    season_runs = (
        filtered_deliveries.groupby("season", as_index=False)["total_runs"]
        .sum()
        .sort_values("season")
    )
    fig_runs = go.Figure(
        go.Scatter(
            x=season_runs["season"],
            y=season_runs["total_runs"],
            mode="lines+markers",
            line=dict(color=THEME["primary_accent"], width=3),
            marker=dict(size=7, color=THEME["primary_accent"]),
            hovertemplate="Season %{x}<br>Total Runs: %{y:,}<extra></extra>",
        )
    )
    style_plotly_fig(
        fig_runs,
        title="Runs Scored Across Seasons",
        x_title="Season",
        y_title="Total Runs",
    )
    st.plotly_chart(fig_runs, use_container_width=True)

with c2:
    matches_per_season = (
        filtered_matches.groupby("season", as_index=False)["id"]
        .count()
        .rename(columns={"id": "matches"})
        .sort_values("season")
    )
    fig_matches = px.bar(
        matches_per_season,
        x="season",
        y="matches",
        color_discrete_sequence=[THEME["secondary_accent"]],
    )
    fig_matches.update_traces(
        hovertemplate="Season %{x}<br>Matches: %{y}<extra></extra>"
    )
    style_plotly_fig(
        fig_matches,
        title="Matches Played Per Season",
        x_title="Season",
        y_title="Matches",
    )
    st.plotly_chart(fig_matches, use_container_width=True)

# Chart 2: Top 10 Run Scorers & Chart 3: Top 10 Wicket Takers
c3, c4 = st.columns(2)
with c3:
    bat_source = (
        filtered_deliveries[filtered_deliveries["batting_team"].isin(sel_teams)]
        if sel_teams
        else filtered_deliveries
    )
    bat_lb = compute_batting_leaderboard(bat_source, min_innings=1, min_balls=1)
    top_bat = bat_lb.head(10).sort_values("runs", ascending=True)
    fig_bat = go.Figure(
        go.Bar(
            x=top_bat["runs"],
            y=top_bat["player"],
            orientation="h",
            marker_color=THEME["primary_accent"],
            text=top_bat["runs"].apply(lambda v: f"{v:,}"),
            textposition="outside",
            hovertemplate="%{y}<br>Runs: %{x:,}<extra></extra>",
        )
    )
    style_plotly_fig(
        fig_bat,
        title="Top 10 Run Scorers",
        x_title="Total Runs",
        height=420,
    )
    st.plotly_chart(fig_bat, use_container_width=True)

with c4:
    bowl_source = (
        filtered_deliveries[filtered_deliveries["bowling_team"].isin(sel_teams)]
        if sel_teams
        else filtered_deliveries
    )
    bowl_lb = compute_bowling_leaderboard(bowl_source, min_innings=1, min_balls=1)
    top_bowl = bowl_lb.head(10).sort_values("wickets", ascending=True)
    fig_bowl = go.Figure(
        go.Bar(
            x=top_bowl["wickets"],
            y=top_bowl["player"],
            orientation="h",
            marker_color=THEME["secondary_accent"],
            text=top_bowl["wickets"],
            textposition="outside",
            hovertemplate="%{y}<br>Wickets: %{x}<extra></extra>",
        )
    )
    style_plotly_fig(
        fig_bowl,
        title="Top 10 Wicket Takers",
        x_title="Total Wickets",
        height=420,
    )
    st.plotly_chart(fig_bowl, use_container_width=True)

# Chart 4: Team Performance (Total Runs Scored by Team)
team_runs_source = (
    filtered_deliveries[filtered_deliveries["batting_team"].isin(sel_teams)]
    if sel_teams
    else filtered_deliveries
)
team_runs = (
    team_runs_source.groupby("batting_team", as_index=False)["total_runs"]
    .sum()
    .sort_values("total_runs", ascending=False)
)
fig_team = px.bar(
    team_runs,
    x="batting_team",
    y="total_runs",
    color_discrete_sequence=[THEME["primary_accent"]],
)
fig_team.update_traces(
    hovertemplate="%{x}<br>Total Runs: %{y:,}<extra></extra>"
)
style_plotly_fig(
    fig_team,
    title="Team Performance: Total Runs Scored",
    x_title="Team",
    y_title="Total Runs",
    height=420,
)
fig_team.update_xaxes(tickangle=-25)
st.plotly_chart(fig_team, use_container_width=True)
