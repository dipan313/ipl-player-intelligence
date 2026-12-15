"""Shared Streamlit UI helpers, caching, theme styling, and Plotly factories."""

from __future__ import annotations

import hashlib
import html
import io
import math
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config.settings import APP_TITLE, ASSETS_DIR, THEME
from modules.data_loader import DatasetBundle, load_and_prepare_datasets
from modules.player_analytics import build_player_directory
from modules.team_analytics import compute_all_teams_comparison


def inject_custom_css() -> None:
    """Inject custom dark-theme CSS into the current Streamlit page without extra block gaps."""
    css_path = ASSETS_DIR / "custom.css"
    if css_path.exists():
        css = css_path.read_text(encoding="utf-8")
        st.html(f"<style>{css}</style>")


@st.cache_data(show_spinner="Loading IPL datasets...")
def _load_default_cached(merge_rebrands: bool) -> DatasetBundle:
    """Load and cache the default data/ CSV datasets."""
    return load_and_prepare_datasets(
        source_label="Default project data/ directory",
        merge_rebrands=merge_rebrands,
        dataset_key=f"default|rebrands={int(merge_rebrands)}",
    )


@st.cache_data(
    show_spinner="Validating and processing uploaded CSVs...",
    hash_funcs={bytes: lambda _: "bytes"},
)
def load_uploaded_bundle_cached(
    matches_bytes: bytes,
    deliveries_bytes: bytes,
    source_label: str,
    merge_rebrands: bool,
    dataset_key: str,
) -> DatasetBundle:
    """Load and cache user-uploaded CSV bytes keyed by content hash."""
    return load_and_prepare_datasets(
        matches_source=io.BytesIO(matches_bytes),
        deliveries_source=io.BytesIO(deliveries_bytes),
        source_label=source_label,
        merge_rebrands=merge_rebrands,
        dataset_key=f"{dataset_key}|rebrands={int(merge_rebrands)}",
    )


def compute_upload_key(matches_bytes: bytes, deliveries_bytes: bytes) -> str:
    """Compute a short deterministic content hash for uploaded CSV pairs."""
    h = hashlib.sha256()
    h.update(matches_bytes)
    h.update(b"|")
    h.update(deliveries_bytes)
    return h.hexdigest()[:16]


def get_dataset_bundle() -> DatasetBundle:
    """Return the active DatasetBundle (uploaded override or default data/)."""
    merge_rebrands = st.session_state.get("merge_rebrands", True)
    uploaded = st.session_state.get("uploaded_csv_bytes")
    if uploaded:
        key = uploaded.get("key") or compute_upload_key(uploaded["matches"], uploaded["deliveries"])
        return load_uploaded_bundle_cached(
            uploaded["matches"],
            uploaded["deliveries"],
            uploaded["label"],
            merge_rebrands,
            key,
        )
    return _load_default_cached(merge_rebrands)


@st.cache_data(show_spinner=False)
def cached_player_directory(
    dataset_key: str,
    _deliveries: pd.DataFrame,
    teams_key: tuple[str, ...],
    seasons_key: tuple[str, ...],
) -> pd.DataFrame:
    """Cache base player directory per dataset and team/season filter tuple."""
    return build_player_directory(
        _deliveries,
        teams=list(teams_key) if teams_key else None,
        seasons=list(seasons_key) if seasons_key else None,
    )


@st.cache_data(show_spinner=False)
def cached_all_teams_comparison(
    dataset_key: str,
    _matches: pd.DataFrame,
    _deliveries: pd.DataFrame,
    seasons_key: tuple[str, ...],
) -> pd.DataFrame:
    """Cache league-wide team comparison per dataset and season filter tuple."""
    return compute_all_teams_comparison(
        _matches,
        _deliveries,
        seasons=list(seasons_key) if seasons_key else None,
    )


def render_sidebar_brand_and_status(bundle: DatasetBundle) -> None:
    """Render top-of-sidebar brand logo, global dataset toggle, and live status indicator."""
    banner_path = ASSETS_DIR / "brand_banner.svg"
    icon_path = ASSETS_DIR / "logo.png"
    if banner_path.exists():
        st.logo(
            str(banner_path),
            size="large",
            icon_image=str(icon_path) if icon_path.exists() else None,
        )

    with st.sidebar:
        st.divider()
        st.toggle(
            "Merge Franchise Rebrands",
            value=st.session_state.get("merge_rebrands", True),
            key="merge_rebrands",
            help="Combine historical franchise names (e.g., Delhi Daredevils → Delhi Capitals, Kings XI Punjab → Punjab Kings, RCB).",
        )

        if bundle.is_loaded:
            m_count = f"{bundle.matches['id'].nunique():,}"
            d_count = f"{len(bundle.deliveries):,}"
            s_count = f"{bundle.matches['season'].nunique()}"
            players = (
                set(bundle.deliveries["batter"].dropna().unique())
                | set(bundle.deliveries["bowler"].dropna().unique())
                | set(bundle.deliveries["non_striker"].dropna().unique())
            )
            p_count = f"{len(players):,}"
            st.markdown(
                f"""
                <div class="status-card">
                    <span class="status-pill status-ok">Dataset Ready</span>
                    <div><strong>Source:</strong> {html.escape(bundle.source_label)}</div>
                    <div><strong>Matches:</strong> {m_count} | <strong>Seasons:</strong> {s_count}</div>
                    <div><strong>Deliveries:</strong> {d_count}</div>
                    <div><strong>Players:</strong> {p_count}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            err_preview = html.escape(bundle.errors[0]) if bundle.errors else "No dataset loaded"
            st.markdown(
                f"""
                <div class="status-card">
                    <span class="status-pill status-err">Dataset Unavailable</span>
                    <div>{err_preview}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_page_header(title: str, description: str) -> None:
    """Render consistent styled header banner on every analytics page."""
    st.markdown(
        f"""
        <div class="page-header">
            <div class="page-header-accent"></div>
            <div class="page-header-body">
                <h1>{html.escape(title)}</h1>
                <p>{html.escape(description)}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_title(title: str) -> None:
    """Render a consistent styled section divider heading."""
    st.markdown(f'<div class="section-title">{html.escape(title)}</div>', unsafe_allow_html=True)


def render_kpi_row(cards: list[dict[str, str]], columns_per_row: int | None = None) -> None:
    """Render a responsive row of rounded KPI cards.

    Each card dict supports: label, value, sub (optional), accent ('gold'|'blue'|'green').
    """
    n = columns_per_row or len(cards)
    cols = st.columns(n)
    for idx, card in enumerate(cards):
        accent = card.get("accent", "gold")
        sub_html = (
            f'<div class="kpi-sub">{html.escape(card["sub"])}</div>'
            if card.get("sub")
            else ""
        )
        with cols[idx % n]:
            st.markdown(
                f"""
                <div class="kpi-card accent-{accent}">
                    <div class="kpi-label">{html.escape(card["label"])}</div>
                    <div class="kpi-value">{html.escape(str(card["value"]))}</div>
                    {sub_html}
                </div>
                """,
                unsafe_allow_html=True,
            )


def require_loaded_dataset(bundle: DatasetBundle) -> bool:
    """Guard pages when dataset is missing or invalid, showing clear setup instructions."""
    if bundle.is_loaded:
        return True

    st.error("IPL dataset is not loaded or failed validation.")
    for err in bundle.errors:
        st.markdown(f"- **{err}**")

    st.info(
        "To resolve this, either place valid `matches.csv` and `deliveries.csv` files into the `data/` folder, "
        "or upload them on the **Dataset Information** page in the sidebar."
    )
    st.markdown(
        """
        **Recommended Public Dataset Sources:**
        - **Cricsheet (ODC-By License):** [https://cricsheet.org/downloads/](https://cricsheet.org/downloads/) (`ipl_male_csv2.zip`)
        - **Kaggle IPL Datasets:** [https://www.kaggle.com/datasets](https://www.kaggle.com/datasets)
        """
    )
    return False


def _extract_finite_numbers(values: Any) -> list[float]:
    """Safely extract finite numeric values from a Plotly trace array."""
    nums: list[float] = []
    for v in values:
        if v is None or pd.isna(v):
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if not math.isnan(f) and not math.isinf(f):
            nums.append(f)
    return nums


def style_plotly_fig(
    fig: go.Figure,
    title: str = "",
    height: int = 400,
    x_title: str = "",
    y_title: str = "",
    show_legend: bool = False,
) -> go.Figure:
    """Apply consistent dark sports-analytics styling to any Plotly figure."""
    right_margin = 24
    top_margin = 48 if title else 24
    x_max_outside = None
    y_max_outside = None

    for trace in fig.data:
        if getattr(trace, "type", None) == "bar" and getattr(trace, "textposition", None) == "outside":
            trace.cliponaxis = False
            if getattr(trace, "orientation", None) == "h" and trace.x is not None:
                vals = _extract_finite_numbers(trace.x)
                if vals and max(vals) > 0:
                    x_max_outside = max(x_max_outside or 0.0, max(vals))
                right_margin = max(right_margin, 64)
            elif trace.y is not None:
                vals = _extract_finite_numbers(trace.y)
                if vals and max(vals) > 0:
                    y_max_outside = max(y_max_outside or 0.0, max(vals))
                top_margin = max(top_margin, 56)

    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=15, color=THEME["primary_text"], family="sans-serif"),
            x=0.01,
        )
        if title
        else None,
        paper_bgcolor=THEME["card_bg"],
        plot_bgcolor=THEME["card_bg"],
        font=dict(color=THEME["primary_text"], size=12),
        height=height,
        margin=dict(l=48, r=right_margin, t=top_margin, b=44),
        showlegend=show_legend,
        legend=dict(
            bgcolor="rgba(20, 27, 45, 0.7)",
            bordercolor=THEME["border"],
            borderwidth=1,
            font=dict(color=THEME["primary_text"]),
        ),
        hoverlabel=dict(
            bgcolor=THEME["secondary_bg"],
            bordercolor=THEME["primary_accent"],
            font=dict(color=THEME["primary_text"]),
        ),
    )
    x_axis_kwargs = dict(
        title=x_title or None,
        gridcolor="rgba(148, 163, 184, 0.12)",
        zerolinecolor="rgba(148, 163, 184, 0.2)",
        tickfont=dict(color=THEME["secondary_text"]),
        title_font=dict(color=THEME["secondary_text"]),
    )
    if x_max_outside is not None:
        x_axis_kwargs["range"] = [0, x_max_outside * 1.18]
    fig.update_xaxes(**x_axis_kwargs)

    y_axis_kwargs = dict(
        title=y_title or None,
        gridcolor="rgba(148, 163, 184, 0.12)",
        zerolinecolor="rgba(148, 163, 184, 0.2)",
        tickfont=dict(color=THEME["secondary_text"]),
        title_font=dict(color=THEME["secondary_text"]),
    )
    if y_max_outside is not None:
        y_axis_kwargs["range"] = [0, y_max_outside * 1.16]
    fig.update_yaxes(**y_axis_kwargs)
    return fig


def get_filter_options(bundle: DatasetBundle) -> dict[str, list[str]]:
    """Return sorted season, team, and venue options from the loaded dataset."""
    seasons = sorted(bundle.matches["season"].dropna().unique().tolist())
    teams = sorted(
        set(bundle.matches["team1"].dropna().unique())
        | set(bundle.matches["team2"].dropna().unique())
    )
    venues = sorted(bundle.matches["venue"].dropna().unique().tolist())
    return {"seasons": seasons, "teams": teams, "venues": venues}


def preferred_index(options: list[str], preferred: str, fallback: int = 0) -> int:
    """Return the index of preferred in options, or fallback if absent."""
    if preferred in options:
        return options.index(preferred)
    return fallback if options else 0


def preferred_default_list(options: list[str], preferred: str) -> list[str]:
    """Return [preferred] if present in options, otherwise an empty list."""
    return [preferred] if preferred in options else []
