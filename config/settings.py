"""Application-wide configuration, theme palette, schemas, and cricket rules."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"

DEFAULT_MATCHES_PATH = DATA_DIR / "matches.csv"
DEFAULT_DELIVERIES_PATH = DATA_DIR / "deliveries.csv"

APP_TITLE = "IPL Player Intelligence"
APP_SUBTITLE = "Historical IPL Cricket Analytics & Player Scouting Platform"
APP_VERSION = "1.0"

# Default UI focus (KKR-associated defaults with safe fallback for custom datasets)
DEFAULT_TEAM = "Kolkata Knight Riders"
DEFAULT_PLAYER_A = "SP Narine"
DEFAULT_PLAYER_B = "AD Russell"
DEFAULT_VENUE = "Eden Gardens, Kolkata"

# Dark sports-analytics colour palette (SRS Section 7.1)
THEME = {
    "bg": "#0B0F19",
    "secondary_bg": "#141B2D",
    "card_bg": "#1B2436",
    "border": "#27324A",
    "primary_accent": "#D6A84F",
    "secondary_accent": "#3B82F6",
    "primary_text": "#F8FAFC",
    "secondary_text": "#94A3B8",
    "success": "#22C55E",
    "error": "#EF4444",
    "warning": "#F59E0B",
    "chart_palette": [
        "#D6A84F",
        "#3B82F6",
        "#22C55E",
        "#A855F7",
        "#EC4899",
        "#14B8A6",
        "#F97316",
    ],
}

# Canonical internal column names (SRS Section 4.2)
REQUIRED_MATCH_COLUMNS = [
    "id",
    "season",
    "date",
    "team1",
    "team2",
    "winner",
    "venue",
    "toss_winner",
    "toss_decision",
    "result",
    "result_margin",
]

REQUIRED_DELIVERY_COLUMNS = [
    "match_id",
    "inning",
    "batting_team",
    "bowling_team",
    "over",
    "batter",
    "bowler",
    "non_striker",
    "batsman_runs",
    "extra_runs",
    "total_runs",
    "extras_type",
    "is_wicket",
    "player_dismissed",
    "dismissal_kind",
]

# Optional granular extras columns (supported when present, e.g. Cricsheet CSV2)
GRANULAR_EXTRAS_COLUMNS = ["wides", "noballs", "byes", "legbyes", "penalty"]

# Safe, unambiguous column alias mappings (external -> canonical)
MATCH_COLUMN_ALIASES = {
    "match_id": "id",
    "matchid": "id",
    "start_date": "date",
    "match_date": "date",
    "win_margin": "result_margin",
}

DELIVERY_COLUMN_ALIASES = {
    "matchid": "match_id",
    "id": "match_id",
    "innings": "inning",
    "batsman": "batter",
    "striker": "batter",
    "runs_off_bat": "batsman_runs",
    "batter_runs": "batsman_runs",
    "extras": "extra_runs",
    "wicket_type": "dismissal_kind",
    "extra_type": "extras_type",
    "nonstriker": "non_striker",
}

# ICC Cricket Scoring Rules (SRS Section 6 + user preference: ICC scoring)
# Bowler-credited dismissals exclude run out, retired hurt, obstructing the field, retired out.
BOWLER_WICKET_KINDS = frozenset(
    {
        "bowled",
        "caught",
        "caught and bowled",
        "lbw",
        "stumped",
        "hit wicket",
    }
)

# Dismissals that do NOT count against a batter's batting average under ICC rules.
# Note: Under ICC scoring, "run out", "retired out", and "obstructing the field" ARE batter dismissals.
BATTER_NOT_OUT_DISMISSALS = frozenset(
    {
        "retired hurt",
        "retired not out",
    }
)

# Cricsheet season normalizations
SEASON_NORMALIZATION = {
    "2007/08": "2008",
    "2009/10": "2010",
    "2020/21": "2020",
}

# Franchise rebrand alias map (optional toggle in UI)
TEAM_REBRAND_ALIASES = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

# T20 Match Phases (1-indexed overs 1..20)
T20_PHASES = {
    "Powerplay (1-6)": (1, 6),
    "Middle (7-15)": (7, 15),
    "Death (16-20)": (16, 20),
}
