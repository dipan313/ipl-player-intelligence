"""Dataset Information, Upload Manager, Schema Diagnostics, and Attribution."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import REQUIRED_DELIVERY_COLUMNS, REQUIRED_MATCH_COLUMNS
from modules.data_loader import validate_uploaded_csv_name
from utils.ui import (
    compute_upload_key,
    get_dataset_bundle,
    load_uploaded_bundle_cached,
    render_kpi_row,
    render_page_header,
    render_section_title,
)

render_page_header(
    "Dataset Information & Upload Manager",
    "Inspect loaded IPL CSV datasets, verify schema integrity, or upload custom matches.csv and deliveries.csv files.",
)

bundle = get_dataset_bundle()

# Upload Alternative Dataset
render_section_title("Upload Custom IPL CSV Datasets")
u1, u2 = st.columns(2)
with u1:
    up_matches = st.file_uploader(
        "Upload matches.csv",
        type=["csv"],
        key="upload_matches_csv",
        help="CSV file containing match-level metadata (id, season, date, team1, team2, winner, venue, etc.).",
    )
with u2:
    up_deliveries = st.file_uploader(
        "Upload deliveries.csv",
        type=["csv"],
        key="upload_deliveries_csv",
        help="CSV file containing ball-by-ball deliveries (match_id, inning, batter, bowler, batsman_runs, etc.).",
    )

b1, b2 = st.columns([1, 4])
with b1:
    if st.button("Load Uploaded CSVs", type="primary", disabled=not (up_matches and up_deliveries)):
        if not (
            validate_uploaded_csv_name(up_matches.name)
            and validate_uploaded_csv_name(up_deliveries.name)
        ):
            st.error("Only .csv files are permitted.")
        else:
            m_bytes = up_matches.getvalue()
            d_bytes = up_deliveries.getvalue()
            label = f"Uploaded ({up_matches.name}, {up_deliveries.name})"
            upload_key = compute_upload_key(m_bytes, d_bytes)
            merge_rebrands = st.session_state.get("merge_rebrands", True)
            test_bundle = load_uploaded_bundle_cached(
                matches_bytes=m_bytes,
                deliveries_bytes=d_bytes,
                source_label=label,
                merge_rebrands=merge_rebrands,
                dataset_key=upload_key,
            )
            if test_bundle.is_loaded:
                st.session_state["uploaded_csv_bytes"] = {
                    "matches": m_bytes,
                    "deliveries": d_bytes,
                    "label": label,
                    "key": upload_key,
                }
                st.session_state.pop("pc_params", None)
                st.session_state.pop("pc_dataset_key", None)
                st.success("Uploaded datasets validated and loaded successfully!")
                st.rerun()
            else:
                st.error("Uploaded dataset failed validation:")
                for err in test_bundle.errors:
                    st.markdown(f"- {err}")

with b2:
    if "uploaded_csv_bytes" in st.session_state:
        if st.button("Reset to Default Project Dataset"):
            del st.session_state["uploaded_csv_bytes"]
            st.session_state.pop("pc_params", None)
            st.session_state.pop("pc_dataset_key", None)
            st.rerun()

# Current Dataset Status & Diagnostics
render_section_title("Active Dataset Summary")
if not bundle.is_loaded:
    st.error("No valid dataset is currently loaded.")
    for err in bundle.errors:
        st.markdown(f"- {err}")
else:
    players_count = len(
        set(bundle.deliveries["batter"].dropna().unique())
        | set(bundle.deliveries["bowler"].dropna().unique())
        | set(bundle.deliveries["non_striker"].dropna().unique())
    )
    teams_count = len(
        set(bundle.matches["team1"].dropna().unique())
        | set(bundle.matches["team2"].dropna().unique())
    )
    render_kpi_row(
        [
            {"label": "Matches Loaded", "value": f"{bundle.matches['id'].nunique():,}", "accent": "gold"},
            {"label": "Deliveries Loaded", "value": f"{len(bundle.deliveries):,}", "accent": "blue"},
            {"label": "Seasons", "value": f"{bundle.matches['season'].nunique()}", "accent": "green"},
            {"label": "Players", "value": f"{players_count:,}", "accent": "gold"},
            {"label": "Teams", "value": f"{teams_count:,}", "accent": "blue"},
        ]
    )

    if bundle.warnings:
        render_section_title("Validation Warnings")
        for w in bundle.warnings:
            st.warning(w)

    renamed_m = bundle.renamed_columns.get("matches", {})
    renamed_d = bundle.renamed_columns.get("deliveries", {})
    if renamed_m or renamed_d:
        render_section_title("Normalized Column Aliases")
        if renamed_m:
            st.write("matches.csv:", renamed_m)
        if renamed_d:
            st.write("deliveries.csv:", renamed_d)

    render_section_title("Missing Values & Schema Check")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**matches.csv Missing Values**")
        m_nulls = pd.DataFrame(
            {
                "Column": REQUIRED_MATCH_COLUMNS,
                "Present": [c in bundle.matches.columns for c in REQUIRED_MATCH_COLUMNS],
                "Missing Count": [
                    int(bundle.matches[c].isna().sum()) if c in bundle.matches.columns else None
                    for c in REQUIRED_MATCH_COLUMNS
                ],
            }
        )
        st.dataframe(m_nulls, use_container_width=True, hide_index=True)

    with c2:
        st.markdown("**deliveries.csv Missing Values**")
        d_nulls = pd.DataFrame(
            {
                "Column": REQUIRED_DELIVERY_COLUMNS,
                "Present": [c in bundle.deliveries.columns for c in REQUIRED_DELIVERY_COLUMNS],
                "Missing Count": [
                    int(bundle.deliveries[c].isna().sum()) if c in bundle.deliveries.columns else None
                    for c in REQUIRED_DELIVERY_COLUMNS
                ],
            }
        )
        st.dataframe(d_nulls, use_container_width=True, hide_index=True)

    render_section_title("Sample Data Preview (Top 5 Rows)")
    with st.expander("Preview matches.csv"):
        st.dataframe(bundle.matches.head(5), use_container_width=True, hide_index=True)
    with st.expander("Preview deliveries.csv"):
        st.dataframe(bundle.deliveries.head(5), use_container_width=True, hide_index=True)

render_section_title("Data Source & Licensing Attribution")
st.markdown(
    """
    - **Primary Historical Dataset:** [Cricsheet](https://cricsheet.org/downloads/) (`ipl_male_csv2.zip`, covering IPL seasons 2008–2026).
    - **License:** Open Data Commons Attribution License (**ODC-By**) — see `data/CRICSHEET_LICENSE.txt`.
    - **Scoring Methodology:** Official ICC rules (run-outs count toward batter dismissals for batting average and are excluded from bowler wickets; wides are excluded from batter balls faced; wides and no-balls are excluded from bowler legal deliveries; byes/legbyes/penalties are excluded from bowler runs conceded; Super Overs are excluded from career player totals).
    """
)
