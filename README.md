# IPL Player Intelligence

A Python and Streamlit sports analytics dashboard for exploring historical Indian Premier League (IPL) player performances, side-by-side comparisons, team trajectories, and downloadable cricket reports.

---

## 1. Project Overview

**IPL Player Intelligence (v1.0)** transforms raw ball-by-ball IPL match and delivery CSV datasets into interactive visualizations, ICC-compliant career statistics, phase-wise T20 splits, and filter-aware CSV reports. The platform is designed for cricket enthusiasts, analysts, talent scouts, and data-science portfolios.

---

## 2. Problem Statement

Historical IPL match records span nearly two decades and hundreds of thousands of deliveries across multiple teams and venues. Extracting reliable insights requires:
- Normalizing inconsistent CSV schemas and season formats across public sources.
- Applying true ICC cricket scoring rules (excluding wides from balls faced, excluding wides/no-balls from legal overs, excluding byes/leg-byes from bowler runs conceded, and separating run-outs from bowler-credited wickets).
- Avoiding misleading zero-fill for missing batting/bowling disciplines or abandoned matches.

This platform centralizes those calculations into a validated, modular analytics pipeline with an interactive dark-theme dashboard.

---

## 3. Features (Version 1.0)

1. **Overview Dashboard:** League KPIs (Matches, Seasons, Teams, Players, Runs, Wickets) + 5 interactive charts filtered by Season, Team, and Venue.
2. **Player Explorer:** Searchable player directory, Team/Season filters, complete batting & bowling career cards (`N/A` vs `0` distinction), season-wise trend charts, and Powerplay/Middle/Death phase splits.
3. **Player Comparison:** Side-by-side batting and bowling comparison over identical season/team windows, percentile-normalized batting radar chart, and Batter-vs-Bowler head-to-head matchup stats.
4. **Batting Analytics:** Qualified leaderboards (minimum innings & minimum balls faced), top individual scores, boundary distribution, season strike-rate trends, and Runs vs Strike Rate scatter analysis.
5. **Bowling Analytics:** Qualified leaderboards (minimum innings & minimum legal balls), cricket overs notation (`4.5`), best bowling figures (`W/R`), 4W/5W hauls, and Economy vs Wickets scatter analysis.
6. **Team Analytics:** Win/Loss/Tie/No-Result classification (abandoned matches never counted as losses), win percentage across seasons, highest team totals, and all-teams comparison.
7. **Reports & Data Export:** Filter-aware CSV downloads for player statistics, batting/bowling leaderboards, player comparisons, and team summaries.
8. **Dataset Information & Upload Manager:** Runtime CSV upload with strict schema & referential integrity validation, column-alias normalization, missing-value diagnostics, and dataset attribution.

---

## 4. Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.11+ (verified on Python 3.12.4) |
| Frontend | Streamlit |
| Data Processing | Pandas |
| Numerical Computing | NumPy |
| Data Visualization | Plotly |
| Testing | Pytest + Streamlit AppTest |
| Deployment | Streamlit Community Cloud |

---

## 5. Application Screenshots

> Run the app locally with `streamlit run app.py` to explore the dark sports-analytics UI across all 8 pages (`#0B0F19` background, `#D6A84F` gold and `#3B82F6` blue accents).

---

## 6. Project Architecture

```text
IPL CSV Datasets (matches.csv, deliveries.csv)
   └──► Data Layer (data_loader.py, validators.py, data_cleaner.py)
           └──► Statistical Engine (statistics.py, player_analytics.py, comparison.py, team_analytics.py)
                   └──► Presentation Layer (app.py + pages/1..8 + Plotly + Custom Dark Theme)
```

### Folder Structure

```text
ipl-player-intelligence/
├── .streamlit/config.toml
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── assets/
│   ├── custom.css
│   └── logo.png
├── config/
│   └── settings.py
├── data/
│   ├── matches.csv
│   ├── deliveries.csv
│   └── CRICSHEET_LICENSE.txt
├── modules/
│   ├── __init__.py
│   ├── data_loader.py
│   ├── data_cleaner.py
│   ├── statistics.py
│   ├── player_analytics.py
│   ├── team_analytics.py
│   └── comparison.py
├── pages/
│   ├── 1_Overview.py
│   ├── 2_Player_Explorer.py
│   ├── 3_Player_Comparison.py
│   ├── 4_Batting_Analytics.py
│   ├── 5_Bowling_Analytics.py
│   ├── 6_Team_Analytics.py
│   ├── 7_Reports.py
│   └── 8_Dataset_Information.py
├── scripts/
│   └── prepare_cricsheet_data.py
├── tests/
│   ├── test_statistics.py
│   ├── test_data_validation.py
│   └── test_player_analytics.py
└── utils/
    ├── __init__.py
    ├── helpers.py
    ├── ui.py
    └── validators.py
```

---

## 7. Dataset Sources & Licensing

- **Included Historical Dataset:** Prepared from [Cricsheet](https://cricsheet.org/downloads/) (`ipl_male_csv2.zip`), covering **1,243 matches** and **295,732 deliveries** across **19 IPL seasons (2008–2026)**.
- **License:** Open Data Commons Attribution License (**ODC-By**). Full license text is included in `data/CRICSHEET_LICENSE.txt`. Attribution: *"Match data provided by Cricsheet (https://cricsheet.org/) under the ODC Attribution License (ODC-By)."*
- **Alternative Compatible Sources:** Public Kaggle IPL `matches.csv` + `deliveries.csv` files can also be uploaded directly through the **Dataset Information** page.

To regenerate `data/matches.csv` and `data/deliveries.csv` from a fresh Cricsheet `ipl_male_csv2.zip`:
```bash
python scripts/prepare_cricsheet_data.py path/to/ipl_male_csv2.zip
```

---

## 8. Dataset Schema

### `matches.csv` (Canonical Columns)
`id`, `season`, `date`, `team1`, `team2`, `winner`, `venue`, `toss_winner`, `toss_decision`, `result`, `result_margin` (plus optional `city`, `player_of_match`, `eliminator`, `method`).

### `deliveries.csv` (Canonical Columns)
`match_id`, `inning`, `batting_team`, `bowling_team`, `over`, `batter`, `bowler`, `non_striker`, `batsman_runs`, `extra_runs`, `total_runs`, `extras_type`, `is_wicket`, `player_dismissed`, `dismissal_kind` (plus optional granular extras `wides`, `noballs`, `byes`, `legbyes`, `penalty`).

Common external column aliases (such as `batsman`, `striker`, `runs_off_bat`, `wicket_type`, `innings`) are automatically normalized without altering source files.

---

## 9. Installation & Local Execution

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   ```
   On Windows:
   ```powershell
   venv\Scripts\activate
   ```
   On macOS / Linux:
   ```bash
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Streamlit application:**
   ```bash
   streamlit run app.py
   ```

4. **Run the test suite:**
   ```bash
   pytest -v
   ```

---

## 10. Statistical Calculation Methodology (ICC Rules)

- **Batting Total Runs:** Sum of `batsman_runs`.
- **Batting Balls Faced:** All deliveries excluding wides (no-balls count as balls faced).
- **Batting Average:** `Total Runs / Times Dismissed`. Under ICC rules, `retired hurt` and `retired not out` do not count as dismissals; `run out`, `bowled`, `caught`, `lbw`, `stumped`, `hit wicket`, `caught and bowled`, `obstructing the field`, and `retired out` count as batter dismissals. Displays `N/A` when dismissals equal zero.
- **Strike Rate:** `(Total Runs / Balls Faced) × 100`.
- **Half-Centuries / Centuries:** Innings with `50 <= runs <= 99` and `runs >= 100`, respectively.
- **Legal Balls Bowled:** Deliveries excluding both wides and no-balls.
- **Overs Notation:** Calculated via `legal_balls // 6` and `legal_balls % 6` (e.g., 29 balls = `4.5`), never decimal arithmetic.
- **Bowler-Credited Wickets:** `bowled`, `caught`, `caught and bowled`, `lbw`, `stumped`, `hit wicket` (excludes `run out`, `retired hurt`, `retired out`, `obstructing the field`).
- **Bowling Runs Conceded:** `batsman_runs + wides + noballs` (excludes `byes`, `legbyes`, and `penalty` runs).
- **Economy Rate:** `Runs Conceded / (Legal Balls / 6)`.
- **Bowling Average & Strike Rate:** `Runs Conceded / Bowler Wickets` and `Legal Balls / Bowler Wickets` (`N/A` when wickets equal zero).
- **Super Overs (`inning > 2`):** Excluded from regular career batting/bowling totals so Super Over deliveries do not skew career records.

---

## 11. Deployment (Streamlit Community Cloud)

1. Push the repository to GitHub (ensure `venv/` and temporary `.zip` archives are excluded via `.gitignore`).
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) and create a new app pointing to `app.py` on your repository branch.
3. Streamlit Community Cloud automatically installs packages from `requirements.txt` and applies `.streamlit/config.toml`.

---

## 12. Known Limitations

- Version 1.0 uses historical CSV datasets only (no live match APIs or real-time score streaming).
- Player name disambiguation relies on the naming consistency of the underlying Cricsheet/Kaggle dataset (e.g., identical spelling per player).
- Uploaded single-column `extras_type` datasets without granular `wides`/`noballs`/`byes` columns cannot distinguish rare simultaneous no-ball + bye deliveries the way Cricsheet CSV2 datasets do.

---

## 13. Future Improvements

- Player role classification (Top-Order, Finisher, Powerplay Bowler, Death Specialist).
- Match-situation win-probability and pressure-index metrics.
- Automated PDF scouting reports.
- SQLite/DuckDB persistence for multi-league T20 expansion.

---

## 14. Author Information

Built with Python, Pandas, NumPy, Plotly, and Streamlit as a sports analytics portfolio platform.
