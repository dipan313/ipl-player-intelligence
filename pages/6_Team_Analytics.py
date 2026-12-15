"""Module 6: Team Analytics."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import DEFAULT_TEAM, THEME
from modules.team_analytics import (
    compute_team_season_table,
    compute_team_summary,
)
from utils.helpers import format_int, format_metric
from utils.ui import (
    cached_all_teams_comparison,
    get_dataset_bundle,
    get_filter_options,
    preferred_index,
    render_kpi_row,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
    style_plotly_fig,
)

render_page_header(
    "Team Analytics",
    "Analyse IPL franchise win-loss records, win percentage trends, scoring totals, and league comparisons.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

opts = get_filter_options(bundle)
teams = opts["teams"]
if not teams:
    st.warning("No teams found in the dataset.")
    st.stop()

f1, f2 = st.columns([1.4, 1.6])
with f1:
    selected_team = st.selectbox(
        "Select IPL Team",
        options=teams,
        index=preferred_index(teams, DEFAULT_TEAM, fallback=0),
        key="ta_team",
    )
with f2:
    sel_seasons = st.multiselect(
        "Filter Seasons (Optional)",
        opts["seasons"],
        placeholder="All seasons (e.g., 2012, 2014, 2024)",
        key="ta_seasons",
    )

summary = compute_team_summary(
    bundle.matches,
    bundle.deliveries,
    selected_team,
    seasons=sel_seasons or None,
)
season_df = compute_team_season_table(
    bundle.matches,
    bundle.deliveries,
    selected_team,
    seasons=sel_seasons or None,
)
all_teams_df = cached_all_teams_comparison(
    bundle.dataset_key,
    bundle.matches,
    bundle.deliveries,
    tuple(sorted(sel_seasons)),
)

render_section_title(f"{selected_team} — Performance Summary")
render_kpi_row(
    [
        {"label": "Total Matches", "value": format_int(summary["total_matches"]), "accent": "gold"},
        {"label": "Matches Won", "value": format_int(summary["wins"]), "accent": "green"},
        {
            "label": "Matches Lost",
            "value": format_int(summary["losses"]),
            "sub": f"Ties: {summary['ties']} | No Result: {summary['no_results']}",
            "accent": "blue",
        },
        {
            "label": "Win Percentage",
            "value": format_metric(summary["win_pct"], 2, "%"),
            "sub": f"Across {summary['decided_matches']} decided matches",
            "accent": "gold",
        },
    ]
)
st.write("")
render_kpi_row(
    [
        {"label": "Total Runs Scored", "value": format_int(summary["runs_scored"]), "accent": "gold"},
        {"label": "Total Wickets Taken", "value": format_int(summary["wickets_taken"]), "accent": "blue"},
        {
            "label": "Highest Team Total",
            "value": format_int(summary["highest_total"], na_text="Not available"),
            "accent": "green",
        },
    ]
)

if season_df.empty:
    st.warning("No match data found for the selected team and seasons.")
    st.stop()

render_section_title("Team Visualizations")
c1, c2 = st.columns(2)
with c1:
    fig1 = go.Figure()
    fig1.add_trace(
        go.Bar(name="Wins", x=season_df["season"], y=season_df["wins"], marker_color=THEME["success"])
    )
    fig1.add_trace(
        go.Bar(name="Losses", x=season_df["season"], y=season_df["losses"], marker_color=THEME["error"])
    )
    fig1.update_layout(barmode="group")
    style_plotly_fig(
        fig1,
        title=f"{selected_team}: Wins vs Losses Per Season",
        x_title="Season",
        y_title="Matches",
        show_legend=True,
    )
    st.plotly_chart(fig1, use_container_width=True)

with c2:
    fig2 = go.Figure(
        go.Scatter(
            x=season_df["season"],
            y=season_df["win_pct"].round(2),
            mode="lines+markers",
            line=dict(color=THEME["primary_accent"], width=3),
            hovertemplate="Season %{x}<br>Win %: %{y:.2f}%<extra></extra>",
        )
    )
    style_plotly_fig(
        fig2,
        title=f"{selected_team}: Win Percentage Across Seasons",
        x_title="Season",
        y_title="Win %",
    )
    fig2.update_yaxes(range=[0, 105])
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    fig3 = px.bar(
        season_df,
        x="season",
        y="runs_scored",
        color_discrete_sequence=[THEME["secondary_accent"]],
    )
    style_plotly_fig(
        fig3,
        title=f"{selected_team}: Runs Scored Per Season",
        x_title="Season",
        y_title="Total Runs",
    )
    st.plotly_chart(fig3, use_container_width=True)

with c4:
    comp_sorted = all_teams_df.sort_values("wins", ascending=True)
    colors = [
        THEME["primary_accent"] if t == selected_team else THEME["secondary_accent"]
        for t in comp_sorted["team"]
    ]
    fig4 = go.Figure(
        go.Bar(
            x=comp_sorted["wins"],
            y=comp_sorted["team"],
            orientation="h",
            marker_color=colors,
            text=comp_sorted["win_pct"].apply(lambda v: format_metric(v, 1, "%")),
            textposition="outside",
            hovertemplate="%{y}<br>Wins: %{x}<br>Win %: %{text}<extra></extra>",
        )
    )
    style_plotly_fig(
        fig4,
        title="All Teams Comparison: Total Wins & Win %",
        x_title="Wins",
        height=max(440, len(comp_sorted) * 28 + 90),
    )
    st.plotly_chart(fig4, use_container_width=True)

render_section_title(f"{selected_team} — Season-Wise Performance Table")
display_season = season_df.copy()
display_season["win_pct"] = display_season["win_pct"].round(2)
st.dataframe(
    display_season[
        [
            "season",
            "matches",
            "wins",
            "losses",
            "ties",
            "no_results",
            "win_pct",
            "runs_scored",
            "wickets_taken",
            "highest_total",
        ]
    ].rename(
        columns={
            "season": "Season",
            "matches": "Matches",
            "wins": "Won",
            "losses": "Lost",
            "ties": "Tied",
            "no_results": "NR",
            "win_pct": "Win %",
            "runs_scored": "Runs",
            "wickets_taken": "Wickets",
            "highest_total": "Highest Total",
        }
    ),
    use_container_width=True,
    hide_index=True,
)
