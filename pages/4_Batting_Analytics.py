"""Module 4: Batting Analytics."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import DEFAULT_TEAM, THEME
from modules.statistics import (
    compute_batting_innings,
    compute_batting_leaderboard,
    filter_deliveries,
)
from utils.ui import (
    get_dataset_bundle,
    get_filter_options,
    preferred_default_list,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
    style_plotly_fig,
)

render_page_header(
    "Batting Analytics",
    "Deep-dive batting leaderboards with qualification thresholds, boundary profiles, and scoring trends.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

opts = get_filter_options(bundle)

f1, f2, f3, f4 = st.columns([1.4, 1.4, 1, 1])
with f1:
    sel_seasons = st.multiselect(
        "Season",
        opts["seasons"],
        placeholder="All seasons (e.g., 2024)",
        key="ba_seasons",
    )
with f2:
    sel_teams = st.multiselect(
        "Batting Team",
        opts["teams"],
        default=preferred_default_list(opts["teams"], DEFAULT_TEAM),
        placeholder="All teams (e.g., Kolkata Knight Riders)",
        key="ba_teams",
    )
with f3:
    min_innings = st.slider("Min Innings", min_value=1, max_value=50, value=5, key="ba_min_inn")
with f4:
    min_balls = st.slider("Min Balls Faced", min_value=1, max_value=1000, value=50, step=10, key="ba_min_balls")

filtered = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    include_super_overs=False,
    team_role="batting",
)

if filtered.empty:
    st.warning("No batting deliveries match the selected season and team filters.")
    st.stop()

bat_lb = compute_batting_leaderboard(
    filtered,
    min_innings=min_innings,
    min_balls=min_balls,
)

render_section_title("Batting Leaderboards")
metric_view = st.selectbox(
    "Rank Leaderboard By",
    [
        "Top Run Scorers",
        "Highest Batting Averages",
        "Highest Strike Rates",
        "Most Sixes",
        "Most Fours",
        "Most Centuries (100+)",
        "Most Half-Centuries (50-99)",
        "Highest Individual Scores",
    ],
    key="ba_rank_by",
)

if bat_lb.empty and metric_view != "Highest Individual Scores":
    st.warning("No batters meet the selected qualification thresholds and filters.")
    st.stop()

if metric_view == "Highest Individual Scores":
    inn_df = compute_batting_innings(filtered)
    top_inn = inn_df.sort_values(["runs", "balls_faced"], ascending=[False, True]).head(25)
    top_inn["score"] = top_inn.apply(
        lambda r: f"{r['runs']}*" if r["not_out"] == 1 else str(r["runs"]), axis=1
    )
    top_inn["sr"] = (top_inn["runs"] / top_inn["balls_faced"].replace(0, float("nan")) * 100).round(2)
    st.dataframe(
        top_inn[
            ["player", "batting_team", "season", "score", "balls_faced", "fours", "sixes", "sr"]
        ].rename(
            columns={
                "player": "Player",
                "batting_team": "Team",
                "season": "Season",
                "score": "Score",
                "balls_faced": "Balls",
                "fours": "4s",
                "sixes": "6s",
                "sr": "SR",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
else:
    sort_map = {
        "Top Run Scorers": ("runs", False),
        "Highest Batting Averages": ("batting_average", False),
        "Highest Strike Rates": ("strike_rate", False),
        "Most Sixes": ("sixes", False),
        "Most Fours": ("fours", False),
        "Most Centuries (100+)": ("hundreds", False),
        "Most Half-Centuries (50-99)": ("fifties", False),
    }
    sort_col, asc = sort_map[metric_view]
    ranked = bat_lb.dropna(subset=[sort_col]).sort_values(sort_col, ascending=asc).head(25)
    display_df = ranked[
        [
            "player",
            "innings",
            "not_outs",
            "runs",
            "balls_faced",
            "highest_score_display",
            "batting_average",
            "strike_rate",
            "fours",
            "sixes",
            "fifties",
            "hundreds",
            "boundary_pct",
        ]
    ].copy()
    for col in ("batting_average", "strike_rate", "boundary_pct"):
        display_df[col] = display_df[col].round(2)
    st.dataframe(
        display_df.rename(
            columns={
                "player": "Player",
                "innings": "Inn",
                "not_outs": "NO",
                "runs": "Runs",
                "balls_faced": "BF",
                "highest_score_display": "HS",
                "batting_average": "Avg",
                "strike_rate": "SR",
                "fours": "4s",
                "sixes": "6s",
                "fifties": "50s",
                "hundreds": "100s",
                "boundary_pct": "Boundary %",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

if bat_lb.empty:
    st.info("Adjust Min Innings / Min Balls thresholds to view qualified batting visualizations.")
    st.stop()

render_section_title("Batting Visualizations")
c1, c2 = st.columns(2)
with c1:
    top_runs = bat_lb.sort_values("runs", ascending=False).head(12).sort_values("runs")
    fig1 = go.Figure(
        go.Bar(
            x=top_runs["runs"],
            y=top_runs["player"],
            orientation="h",
            marker_color=THEME["primary_accent"],
            text=top_runs["runs"],
            textposition="outside",
        )
    )
    style_plotly_fig(fig1, title="Top Run Scorers (Qualified)", x_title="Runs", height=420)
    st.plotly_chart(fig1, use_container_width=True)

with c2:
    top_sr = bat_lb.dropna(subset=["strike_rate"]).sort_values("strike_rate", ascending=False).head(12).sort_values("strike_rate")
    fig2 = go.Figure(
        go.Bar(
            x=top_sr["strike_rate"].round(2),
            y=top_sr["player"],
            orientation="h",
            marker_color=THEME["secondary_accent"],
            text=top_sr["strike_rate"].round(1),
            textposition="outside",
        )
    )
    style_plotly_fig(fig2, title="Strike Rate Comparison (Qualified)", x_title="Strike Rate", height=420)
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    top_bound = bat_lb.sort_values("runs", ascending=False).head(12)
    fig3 = go.Figure()
    fig3.add_trace(
        go.Bar(name="Fours (4s)", x=top_bound["player"], y=top_bound["fours"], marker_color=THEME["secondary_accent"])
    )
    fig3.add_trace(
        go.Bar(name="Sixes (6s)", x=top_bound["player"], y=top_bound["sixes"], marker_color=THEME["primary_accent"])
    )
    fig3.update_layout(barmode="stack")
    style_plotly_fig(fig3, title="Boundary Distribution (4s vs 6s)", y_title="Count", show_legend=True, height=400)
    fig3.update_xaxes(tickangle=-25)
    st.plotly_chart(fig3, use_container_width=True)

with c4:
    season_bat = (
        filtered.groupby("season", as_index=False)
        .agg(runs=("batsman_runs", "sum"), balls=("is_ball_faced", "sum"))
        .sort_values("season")
    )
    season_bat["strike_rate"] = (season_bat["runs"] / season_bat["balls"].replace(0, float("nan"))) * 100.0
    fig4 = go.Figure(
        go.Scatter(
            x=season_bat["season"],
            y=season_bat["strike_rate"].round(2),
            mode="lines+markers",
            line=dict(color=THEME["success"], width=3),
            hovertemplate="Season %{x}<br>League Bat SR: %{y:.2f}<extra></extra>",
        )
    )
    style_plotly_fig(fig4, title="Season-Wise Batting Strike Rate Trend", x_title="Season", y_title="Strike Rate", height=400)
    st.plotly_chart(fig4, use_container_width=True)

# Scatter: Runs vs Strike Rate
scatter_kwargs: dict = {
    "x": "strike_rate",
    "y": "runs",
    "hover_name": "player",
    "hover_data": {"innings": True, "balls_faced": True, "fours": True, "sixes": True},
}
if bat_lb["sixes"].max() > 0:
    scatter_kwargs["size"] = "sixes"
if bat_lb["batting_average"].notna().any():
    scatter_kwargs["color"] = "batting_average"
    scatter_kwargs["color_continuous_scale"] = ["#3B82F6", "#D6A84F", "#22C55E"]

fig5 = px.scatter(bat_lb, **scatter_kwargs)
style_plotly_fig(
    fig5,
    title="Runs vs Strike Rate (Bubble Size = Sixes, Colour = Batting Average)",
    x_title="Strike Rate",
    y_title="Total Runs",
    height=440,
)
st.plotly_chart(fig5, use_container_width=True)
