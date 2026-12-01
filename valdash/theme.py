"""Design tokens shared by the static report, the Plotly figures and the Streamlit app.

Source: design/SPEC.md (dark esports stat-site look; original design, no third-party branding).
"""
from __future__ import annotations

import hashlib

import plotly.graph_objects as go
import plotly.io as pio

C = {
    "bg0": "#0B0F17", "bg1": "#0F1520", "surface": "#131A26", "surface2": "#1A2232",
    "border": "#263043", "border_strong": "#34405A",
    "text": "#ECE8E1", "text2": "#A7B0C0", "muted": "#8590A3",
    "accent": "#FF5468", "accent_soft": "rgba(255,84,104,.14)",
    "win": "#35D49A", "win_soft": "rgba(53,212,154,.10)",
    "loss": "#FF6B6B", "loss_soft": "rgba(255,107,107,.10)", "draw": "#8C96A8",
    "notice_bg": "rgba(242,193,78,.10)", "notice_border": "#F2C14E",
}
SERIES = ["#56B4E9", "#F0A030", "#2EC4A0", "#E08CC0", "#F0E442", "#FF7A45"]
SEQUENTIAL = ["#131A26", "#1F4E6B", "#2E86AB", "#56B4E9", "#C9ECFF"]
DIVERGING = ["#F0A030", "#1A2232", "#56B4E9"]
SEQ_SCALE = [[0, SEQUENTIAL[0]], [.25, SEQUENTIAL[1]], [.5, SEQUENTIAL[2]], [.75, SEQUENTIAL[3]], [1, SEQUENTIAL[4]]]
DIV_SCALE = [[0, DIVERGING[0]], [.5, DIVERGING[1]], [1, DIVERGING[2]]]
GRID = "#222B3B"

TIERS = [  # (min_pct, name, color)
    (90, "Elite", "#F2C14E"),
    (75, "Strong", "#A594FF"),
    (50, "Above avg", "#5CC8FF"),
    (25, "Below avg", "#8C96A8"),
    (0, "Low", "#8C96A8"),
]

FONT_DISPLAY = '"Barlow Condensed", "Arial Narrow", "Roboto Condensed", system-ui, sans-serif'
FONT_BODY = 'Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
FONT_MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace'
FONTS_LINK = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
              '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
              '<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700'
              '&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">')


def tier(pct: float) -> tuple[str, str]:
    """(tier name, colour) for a 0–100 percentile (higher = better)."""
    if pct != pct:  # NaN
        return "n/a", C["muted"]
    for lo, name, col in TIERS:
        if pct >= lo:
            return name, col
    return TIERS[-1][1], TIERS[-1][2]


def badge_text(pct: float) -> str:
    """'Top 12%' for strong values, 'Bottom 18%' for weak ones."""
    if pct != pct:
        return "—"
    if pct >= 50:
        return f"Top {max(1, round(100 - pct))}%"
    return f"Bottom {max(1, round(pct))}%"


def register_plotly_template() -> str:
    """Register the dark Plotly template (SPEC section e) as ``valdash_dark``; returns its name."""
    axis = dict(gridcolor=GRID, gridwidth=1, zeroline=True, zerolinecolor=C["border_strong"],
                linecolor=C["border"], tickcolor=C["border"], ticks="outside", ticklen=4, showline=True,
                automargin=True, tickfont=dict(color=C["muted"], size=11),
                title=dict(font=dict(color=C["text2"], size=12)))
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor=C["surface"], plot_bgcolor=C["surface"],
        font=dict(family=FONT_BODY, color=C["text2"], size=12),
        title=dict(font=dict(family=FONT_DISPLAY, color=C["text"], size=16), x=0, xanchor="left",
                   xref="container", pad=dict(l=12)),
        colorway=SERIES,
        xaxis=axis, yaxis=axis,
        hoverlabel=dict(bgcolor=C["surface2"], bordercolor=C["border_strong"], align="left",
                        font=dict(family=FONT_BODY, color=C["text"], size=12)),
        legend=dict(orientation="h", x=0, xanchor="left", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)",
                    font=dict(color=C["text2"], size=12), itemclick="toggleothers", title=dict(text="")),
        colorscale=dict(sequential=SEQ_SCALE, diverging=DIV_SCALE),
        bargap=.25, bargroupgap=.08, hovermode="closest",
        margin=dict(l=48, r=16, t=24, b=40),
    )
    t.data.scatter = [go.Scatter(marker=dict(size=7, line=dict(color=C["bg0"], width=1)), line=dict(width=2))]
    t.data.heatmap = [go.Heatmap(colorscale=SEQ_SCALE)]
    pio.templates["valdash_dark"] = t
    return "valdash_dark"


# ---- additions for figures / report (additive helpers) ----
PLOTLY_CONFIG = {"displaylogo": False, "responsive": True,
                 "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}
ROLE_GLYPH = {"Duelist": "▲", "Initiator": "◆", "Controller": "●", "Sentinel": "■", "Flex": "◇"}
VERDICT = {"strong": "#2EC4A0", "moderate": "#5CC8FF", "weak": "#8C96A8"}
TEAM_BAR = "#2E86AB"      # team-level (non-player) bars
OTHERS = C["muted"]       # non-squad players in scatters


def player_colors(names) -> dict:
    """Fixed series colour per squad player, in roster order."""
    return {n: SERIES[i % len(SERIES)] for i, n in enumerate(names)}


def monogram_hue(name: str) -> str:
    """Stable colour for a map / agent monogram, shared by the report and the app.

    Uses an MD5 digest (not Python's per-process salted ``hash()``) so the colour is identical across runs and front ends.
    """
    digest = hashlib.md5(str(name).strip().lower().encode("utf-8")).hexdigest()
    return SERIES[int(digest[:8], 16) % len(SERIES)]


def hue_for(text: str) -> str:
    """Deterministic series colour for a label (map / agent monograms); alias of :func:`monogram_hue`."""
    return monogram_hue(text)


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"
