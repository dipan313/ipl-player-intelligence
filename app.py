"""IPL Player Intelligence - Main Streamlit entrypoint and navigation."""

from __future__ import annotations

import streamlit as st

from config.settings import APP_TITLE, ASSETS_DIR
from utils.ui import (
    get_dataset_bundle,
    inject_custom_css,
    render_sidebar_brand_and_status,
)

icon_path = ASSETS_DIR / "logo.png"

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=str(icon_path) if icon_path.exists() else "🏏",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()
bundle = get_dataset_bundle()
render_sidebar_brand_and_status(bundle)

pages = [
    st.Page("pages/1_Overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("pages/2_Player_Explorer.py", title="Player Explorer", icon=":material/person_search:"),
    st.Page("pages/3_Player_Comparison.py", title="Player Comparison", icon=":material/compare_arrows:"),
    st.Page("pages/4_Batting_Analytics.py", title="Batting Analytics", icon=":material/sports_cricket:"),
    st.Page("pages/5_Bowling_Analytics.py", title="Bowling Analytics", icon=":material/track_changes:"),
    st.Page("pages/6_Team_Analytics.py", title="Team Analytics", icon=":material/groups:"),
    st.Page("pages/7_Reports.py", title="Reports & Downloads", icon=":material/download:"),
    st.Page("pages/8_Dataset_Information.py", title="Dataset Information", icon=":material/database:"),
]

nav = st.navigation(pages)
nav.run()
