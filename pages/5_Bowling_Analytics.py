"""Module 5: Bowling Analytics."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import DEFAULT_TEAM, THEME
from modules.statistics import (
    compute_bowling_innings,
    compute_bowling_leaderboard,
    filter_deliveries,
)
from utils.helpers import format_overs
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
    "Bowling Analytics",
    "Explore IPL bowling leaderboards with legal-ball qualification filters, economy profiles, and wicket trends.",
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
        key="bo_seasons",
    )
with f2:
    sel_teams = st.multiselect(
        "Bowling Team",
        opts["teams"],
        default=preferred_default_list(opts["teams"], DEFAULT_TEAM),
        placeholder="All teams (e.g., Kolkata Knight Riders)",
        key="bo_teams",
    )
with f3:
    min_innings = st.slider("Min Innings", min_value=1, max_value=50, value=5, key="bo_min_inn")
with f4:
    min_balls = st.slider(
        "Min Legal Balls Bowled",
        min_value=6,
        max_value=1000,
        value=60,
        step=12,
        key="bo_min_balls",
    )

filtered = filter_deliveries(
    bundle.deliveries,
    seasons=sel_seasons or None,
    teams=sel_teams or None,
    include_super_overs=False,
    team_role="bowling",
)

if filtered.empty:
    st.warning("No bowling deliveries match the selected season and team filters.")
    st.stop()

bowl_lb = compute_bowling_leaderboard(
    filtered,
    min_innings=min_innings,
    min_balls=min_balls,
)

render_section_title("Bowling Leaderboards")
metric_view = st.selectbox(
    "Rank Leaderboard By",
    [
        "Top Wicket Takers",
        "Best Economy Rates",
        "Best Bowling Averages",
        "Best Bowling Strike Rates",
        "Most Four-Wicket Hauls",
        "Most Five-Wicket Hauls",
        "Best Bowling Figures (Innings)",
    ],
    key="bo_rank_by",
)

if bowl_lb.empty and metric_view != "Best Bowling Figures (Innings)":
    st.warning("No bowlers meet the selected qualification thresholds and filters.")
    st.stop()

if metric_view == "Best Bowling Figures (Innings)":
    inn_df = compute_bowling_innings(filtered)
    top_inn = inn_df.sort_values(
        ["wickets", "runs_conceded", "legal_balls"], ascending=[False, True, False]
    ).head(25)
    top_inn["overs"] = top_inn["legal_balls"].apply(format_overs)
    top_inn["figures"] = top_inn["wickets"].astype(str) + "/" + top_inn["runs_conceded"].astype(str)
    top_inn["econ"] = (
        top_inn["runs_conceded"] / (top_inn["legal_balls"].replace(0, float("nan")) / 6.0)
    ).round(2)
    st.dataframe(
        top_inn[
            ["player", "bowling_team", "season", "figures", "overs", "runs_conceded", "wickets", "econ"]
        ].rename(
            columns={
                "player": "Player",
                "bowling_team": "Team",
                "season": "Season",
                "figures": "Figures",
                "overs": "Overs",
                "runs_conceded": "Runs",
                "wickets": "Wkts",
                "econ": "Econ",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
else:
    sort_map = {
        "Top Wicket Takers": ("wickets", False),
        "Best Economy Rates": ("economy_rate", True),
        "Best Bowling Averages": ("bowling_average", True),
        "Best Bowling Strike Rates": ("bowling_strike_rate", True),
        "Most Four-Wicket Hauls": ("four_wickets", False),
        "Most Five-Wicket Hauls": ("five_wickets", False),
    }
    sort_col, asc = sort_map[metric_view]
    ranked = bowl_lb.dropna(subset=[sort_col]).sort_values(sort_col, ascending=asc).head(25)
    display_df = ranked[
        [
            "player",
            "innings",
            "overs",
            "legal_balls",
            "runs_conceded",
            "wickets",
            "economy_rate",
            "bowling_average",
            "bowling_strike_rate",
            "best_bowling",
            "four_wickets",
            "five_wickets",
            "dot_ball_pct",
        ]
    ].copy()
    for col in ("economy_rate", "bowling_average", "bowling_strike_rate", "dot_ball_pct"):
        display_df[col] = display_df[col].round(2)
    st.dataframe(
        display_df.rename(
            columns={
                "player": "Player",
                "innings": "Inn",
                "overs": "Overs",
                "legal_balls": "Balls",
                "runs_conceded": "Runs",
                "wickets": "Wkts",
                "economy_rate": "Econ",
                "bowling_average": "Avg",
                "bowling_strike_rate": "SR",
                "best_bowling": "BBI",
                "four_wickets": "4W",
                "five_wickets": "5W",
                "dot_ball_pct": "Dot %",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

if bowl_lb.empty:
    st.info("Adjust Min Innings / Min Legal Balls thresholds to view qualified bowling visualizations.")
    st.stop()

render_section_title("Bowling Visualizations")
c1, c2 = st.columns(2)
with c1:
    top_w = bowl_lb.sort_values("wickets", ascending=False).head(12).sort_values("wickets")
    fig1 = go.Figure(
        go.Bar(
            x=top_w["wickets"],
            y=top_w["player"],
            orientation="h",
            marker_color=THEME["secondary_accent"],
            text=top_w["wickets"],
            textposition="outside",
        )
    )
    style_plotly_fig(fig1, title="Top Wicket Takers (Qualified)", x_title="Wickets", height=420)
    st.plotly_chart(fig1, use_container_width=True)

with c2:
    top_econ = bowl_lb.dropna(subset=["economy_rate"]).sort_values("economy_rate", ascending=True).head(12).sort_values("economy_rate", ascending=False)
    fig2 = go.Figure(
        go.Bar(
            x=top_econ["economy_rate"].round(2),
            y=top_econ["player"],
            orientation="h",
            marker_color=THEME["success"],
            text=top_econ["economy_rate"].round(2),
            textposition="outside",
        )
    )
    style_plotly_fig(fig2, title="Best Economy Rates (Qualified)", x_title="Economy Rate", height=420)
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    top_avg = bowl_lb.dropna(subset=["bowling_average"]).sort_values("bowling_average", ascending=True).head(12).sort_values("bowling_average", ascending=False)
    fig3 = go.Figure(
        go.Bar(
            x=top_avg["bowling_average"].round(2),
            y=top_avg["player"],
            orientation="h",
            marker_color=THEME["primary_accent"],
            text=top_avg["bowling_average"].round(2),
            textposition="outside",
        )
    )
    style_plotly_fig(fig3, title="Best Bowling Averages (Qualified)", x_title="Bowling Average", height=420)
    st.plotly_chart(fig3, use_container_width=True)

with c4:
    season_wkts = (
        filtered.groupby("season", as_index=False)["is_bowler_wicket"]
        .sum()
        .rename(columns={"is_bowler_wicket": "wickets"})
        .sort_values("season")
    )
    fig4 = go.Figure(
        go.Scatter(
            x=season_wkts["season"],
            y=season_wkts["wickets"],
            mode="lines+markers",
            line=dict(color=THEME["primary_accent"], width=3),
            hovertemplate="Season %{x}<br>Bowler Wickets: %{y:,}<extra></extra>",
        )
    )
    style_plotly_fig(fig4, title="Bowler-Credited Wickets Per Season", x_title="Season", y_title="Wickets", height=420)
    st.plotly_chart(fig4, use_container_width=True)

# Scatter: Economy vs Wickets
scatter_kwargs: dict = {
    "x": "economy_rate",
    "y": "wickets",
    "hover_name": "player",
    "hover_data": {"overs": True, "runs_conceded": True, "bowling_average": ":.2f"},
}
if bowl_lb["legal_balls"].max() > 0:
    scatter_kwargs["size"] = "legal_balls"
if bowl_lb["bowling_strike_rate"].notna().any():
    scatter_kwargs["color"] = "bowling_strike_rate"
    scatter_kwargs["color_continuous_scale"] = ["#22C55E", "#D6A84F", "#EF4444"]

fig5 = px.scatter(bowl_lb, **scatter_kwargs)
style_plotly_fig(
    fig5,
    title="Economy Rate vs Wickets (Bubble Size = Legal Balls, Colour = Bowling SR)",
    x_title="Economy Rate",
    y_title="Wickets",
    height=440,
)
st.plotly_chart(fig5, use_container_width=True)
