"""Module 3: Player Comparison."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from config.settings import DEFAULT_PLAYER_A, DEFAULT_PLAYER_B, THEME
from modules.comparison import compare_players
from modules.player_analytics import get_all_players
from utils.helpers import format_metric
from utils.ui import (
    get_dataset_bundle,
    get_filter_options,
    preferred_index,
    render_page_header,
    render_section_title,
    require_loaded_dataset,
    style_plotly_fig,
)

render_page_header(
    "Player Comparison",
    "Compare two IPL players head-to-head across identical seasons and teams with radar percentiles and matchup history.",
)

bundle = get_dataset_bundle()
if not require_loaded_dataset(bundle):
    st.stop()

players = get_all_players(bundle.deliveries)
if len(players) < 2:
    st.warning("At least two players are required in the dataset to run a comparison.")
    st.stop()

opts = get_filter_options(bundle)

with st.form("player_comparison_form"):
    c1, c2, c3, c4 = st.columns([1.4, 1.4, 1.2, 1.2])
    with c1:
        player_a = st.selectbox(
            "Player A",
            options=players,
            index=preferred_index(players, DEFAULT_PLAYER_A, fallback=0),
        )
    with c2:
        player_b = st.selectbox(
            "Player B",
            options=players,
            index=preferred_index(players, DEFAULT_PLAYER_B, fallback=1),
        )
    with c3:
        sel_seasons = st.multiselect(
            "Season(s)",
            opts["seasons"],
            placeholder="All seasons (e.g., 2024)",
        )
    with c4:
        sel_teams = st.multiselect(
            "Team(s)",
            opts["teams"],
            placeholder="All teams (e.g., Kolkata Knight Riders)",
        )

    submitted = st.form_submit_button("Compare Players", type="primary")

if (
    submitted
    or "pc_params" not in st.session_state
    or st.session_state.get("pc_dataset_key") != bundle.dataset_key
    or st.session_state["pc_params"].get("player_a") not in players
    or st.session_state["pc_params"].get("player_b") not in players
):
    st.session_state["pc_params"] = {
        "player_a": player_a,
        "player_b": player_b,
        "seasons": sel_seasons,
        "teams": sel_teams,
    }
    st.session_state["pc_dataset_key"] = bundle.dataset_key

params = st.session_state["pc_params"]
pa = params["player_a"]
pb = params["player_b"]

if pa == pb:
    st.warning("Please select two different players to compare.")
    st.stop()

result = compare_players(
    bundle.deliveries,
    player_a=pa,
    player_b=pb,
    seasons=params["seasons"] or None,
    teams=params["teams"] or None,
)

bat_df = result["batting_table"]
bowl_df = result["bowling_table"]
radar_df = result["radar_df"]

# Batting Comparison
render_section_title("Batting Comparison")
b_left, b_right = st.columns([1.05, 1.15])
with b_left:
    st.dataframe(
        bat_df[["Metric", pa, pb]],
        use_container_width=True,
        hide_index=True,
        height=455,
    )

with b_right:
    vol_metrics = ["Total Runs", "Fours", "Sixes"]
    rate_metrics = ["Batting Average", "Strike Rate"]
    sub_vol = bat_df[bat_df["Metric"].isin(vol_metrics)]
    sub_rate = bat_df[bat_df["Metric"].isin(rate_metrics)]

    fig_bat_cmp = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=("Counting Volume", "Average & Strike Rate"),
        horizontal_spacing=0.14,
    )
    fig_bat_cmp.add_trace(
        go.Bar(
            name=pa,
            x=sub_vol["Metric"],
            y=sub_vol[f"{pa}_num"].fillna(0),
            marker_color=THEME["primary_accent"],
            legendgroup="pa",
        ),
        row=1,
        col=1,
    )
    fig_bat_cmp.add_trace(
        go.Bar(
            name=pb,
            x=sub_vol["Metric"],
            y=sub_vol[f"{pb}_num"].fillna(0),
            marker_color=THEME["secondary_accent"],
            legendgroup="pb",
        ),
        row=1,
        col=1,
    )
    fig_bat_cmp.add_trace(
        go.Bar(
            name=pa,
            x=sub_rate["Metric"],
            y=sub_rate[f"{pa}_num"].fillna(0),
            marker_color=THEME["primary_accent"],
            legendgroup="pa",
            showlegend=False,
        ),
        row=1,
        col=2,
    )
    fig_bat_cmp.add_trace(
        go.Bar(
            name=pb,
            x=sub_rate["Metric"],
            y=sub_rate[f"{pb}_num"].fillna(0),
            marker_color=THEME["secondary_accent"],
            legendgroup="pb",
            showlegend=False,
        ),
        row=1,
        col=2,
    )
    fig_bat_cmp.update_layout(barmode="group")
    style_plotly_fig(
        fig_bat_cmp,
        title="Side-by-Side Batting Comparison",
        show_legend=True,
        height=455,
    )
    st.plotly_chart(fig_bat_cmp, use_container_width=True)

# Radar Chart (Percentile Normalized)
render_section_title("Batting Profile Radar (Percentile Rank vs Qualified Peers)")
if radar_df.empty or (
    result["profile_a"]["batting"] is None and result["profile_b"]["batting"] is None
):
    st.info("Batting radar chart is Not available for the selected filters.")
else:
    categories = radar_df["metric"].tolist() + [radar_df["metric"].iloc[0]]
    vals_a = radar_df[f"{pa}_pct"].tolist() + [radar_df[f"{pa}_pct"].iloc[0]]
    vals_b = radar_df[f"{pb}_pct"].tolist() + [radar_df[f"{pb}_pct"].iloc[0]]

    fig_radar = go.Figure()
    fig_radar.add_trace(
        go.Scatterpolar(
            r=vals_a,
            theta=categories,
            fill="toself",
            name=pa,
            line=dict(color=THEME["primary_accent"], width=2.5),
            fillcolor="rgba(214, 168, 79, 0.22)",
        )
    )
    fig_radar.add_trace(
        go.Scatterpolar(
            r=vals_b,
            theta=categories,
            fill="toself",
            name=pb,
            line=dict(color=THEME["secondary_accent"], width=2.5),
            fillcolor="rgba(59, 130, 246, 0.22)",
        )
    )
    fig_radar.update_layout(
        polar=dict(
            bgcolor=THEME["card_bg"],
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                gridcolor="rgba(148, 163, 184, 0.2)",
                tickfont=dict(color=THEME["secondary_text"]),
            ),
            angularaxis=dict(
                gridcolor="rgba(148, 163, 184, 0.2)",
                tickfont=dict(color=THEME["primary_text"]),
            ),
        ),
        paper_bgcolor=THEME["card_bg"],
        font=dict(color=THEME["primary_text"]),
        height=430,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.05, x=0.01),
    )
    st.plotly_chart(fig_radar, use_container_width=True)

# Bowling Comparison
render_section_title("Bowling Comparison")
w_left, w_right = st.columns([1.05, 1.15])
with w_left:
    st.dataframe(
        bowl_df[["Metric", pa, pb]],
        use_container_width=True,
        hide_index=True,
        height=420,
    )

with w_right:
    if result["profile_a"]["bowling"] is None and result["profile_b"]["bowling"] is None:
        st.info("Bowling statistics are Not available for both players under the selected filters.")
    else:
        bowl_vol = ["Total Wickets"]
        bowl_rates = ["Bowling Average", "Economy Rate", "Bowling Strike Rate"]
        sub_bvol = bowl_df[bowl_df["Metric"].isin(bowl_vol)]
        sub_brate = bowl_df[bowl_df["Metric"].isin(bowl_rates)]

        fig_bowl_cmp = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=("Wickets", "Bowling Rates (Lower is Better)"),
            column_widths=[0.32, 0.68],
            horizontal_spacing=0.14,
        )
        fig_bowl_cmp.add_trace(
            go.Bar(
                name=pa,
                x=sub_bvol["Metric"],
                y=sub_bvol[f"{pa}_num"].fillna(0),
                marker_color=THEME["primary_accent"],
                legendgroup="pa",
            ),
            row=1,
            col=1,
        )
        fig_bowl_cmp.add_trace(
            go.Bar(
                name=pb,
                x=sub_bvol["Metric"],
                y=sub_bvol[f"{pb}_num"].fillna(0),
                marker_color=THEME["secondary_accent"],
                legendgroup="pb",
            ),
            row=1,
            col=1,
        )
        fig_bowl_cmp.add_trace(
            go.Bar(
                name=pa,
                x=sub_brate["Metric"],
                y=sub_brate[f"{pa}_num"].fillna(0),
                marker_color=THEME["primary_accent"],
                legendgroup="pa",
                showlegend=False,
            ),
            row=1,
            col=2,
        )
        fig_bowl_cmp.add_trace(
            go.Bar(
                name=pb,
                x=sub_brate["Metric"],
                y=sub_brate[f"{pb}_num"].fillna(0),
                marker_color=THEME["secondary_accent"],
                legendgroup="pb",
                showlegend=False,
            ),
            row=1,
            col=2,
        )
        fig_bowl_cmp.update_layout(barmode="group")
        style_plotly_fig(
            fig_bowl_cmp,
            title="Side-by-Side Bowling Comparison",
            show_legend=True,
            height=420,
        )
        st.plotly_chart(fig_bowl_cmp, use_container_width=True)

# Head-to-Head Matchup Card
render_section_title("Head-to-Head Matchups (Batter vs Bowler)")
h1, h2 = st.columns(2)
for col, h2h_data, title in [
    (h1, result["h2h_a_vs_b"], f"{pa} batting vs {pb} bowling"),
    (h2, result["h2h_b_vs_a"], f"{pb} batting vs {pa} bowling"),
]:
    with col:
        if h2h_data is None:
            st.info(f"{title}: No direct deliveries recorded.")
        else:
            st.markdown(f"**{title}**")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Balls", f"{h2h_data['balls']}")
            m2.metric("Runs", f"{h2h_data['runs']}")
            m3.metric("Dismissals", f"{h2h_data['dismissals']}")
            m4.metric("Strike Rate", format_metric(h2h_data["strike_rate"], 1))
            m5, m6, m7, m8 = st.columns(4)
            m5.metric("Average", format_metric(h2h_data["average"], 2))
            m6.metric("Dot %", format_metric(h2h_data["dot_ball_pct"], 1, "%"))
            m7.metric("Fours", f"{h2h_data['fours']}")
            m8.metric("Sixes", f"{h2h_data['sixes']}")
