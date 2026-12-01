"""HTML/CSS building blocks for the Streamlit app (dark stat-site look, design/SPEC.md).

Every function returns an HTML string for ``st.markdown(..., unsafe_allow_html=True)``.
All data-derived text goes through ``html.escape``.
"""
from __future__ import annotations

import math
from html import escape

import pandas as pd

from .theme import C, FONT_BODY, FONT_DISPLAY, FONT_MONO, FONTS_LINK, VERDICT, badge_text, monogram_hue, tier

ROLE_GLYPH = {"Duelist": "▲", "Initiator": "◆", "Controller": "●", "Sentinel": "■"}


def _e(x) -> str:
    return escape(str(x), quote=True)


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def _hue(name: str) -> str:
    """Monogram colour; same stable hash as the static report (theme.monogram_hue)."""
    return monogram_hue(name)


def _rgba(hex_col: str, a: float) -> str:
    h = hex_col.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def initials(name: str) -> str:
    parts = [p for p in str(name).replace("/", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return str(name)[:2].upper()


def css() -> str:
    c = C
    return FONTS_LINK + f"""
<style>
:root {{ --accent:{c['accent']}; }}
.block-container {{ max-width: 1200px; padding-top: 4rem; padding-bottom: 3rem; }}
[data-testid="stHeader"] {{ background: rgba(11,15,23,.92); backdrop-filter: blur(6px); border-bottom:1px solid {c['border']}; }}
html, body, [class*="css"] {{ font-family: {FONT_BODY}; }}
h1, h2, h3, h4 {{ font-family: {FONT_DISPLAY} !important; text-transform: uppercase; letter-spacing: .04em; }}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{ font-size: 1.1rem; letter-spacing: .08em; }}
/* native metrics as cards */
[data-testid="stMetric"] {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:8px; padding:14px 16px; }}
[data-testid="stMetricLabel"] p {{ font-family:{FONT_DISPLAY}; text-transform:uppercase; letter-spacing:.04em;
   font-weight:600; font-size:12px; color:{c['muted']}; }}
[data-testid="stMetricValue"] {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:34px; font-variant-numeric:tabular-nums; }}
[data-testid="stMetricDelta"] {{ color:{c['muted']} !important; background:transparent !important; padding-left:0 !important;
   font-size:12px; font-variant-numeric:tabular-nums; }}
[data-testid="stMetricDelta"] svg {{ display:none; }}
/* tabs */
.stTabs [role="tablist"] {{ gap: 2px; border-bottom:1px solid {c['border']}; }}
.stTabs [role="tab"] {{ padding: 8px 10px; border-radius: 6px 6px 0 0; }}
.stTabs [role="tab"] p {{ font-family:{FONT_DISPLAY}; text-transform:uppercase; letter-spacing:.05em; font-weight:600; font-size:14px; }}
.stTabs [role="tab"][aria-selected="true"] {{ background:{c['accent_soft']}; }}
.stTabs [role="tab"][aria-selected="true"] p {{ color:{c['text']}; }}
[data-testid="stDataFrame"] {{ font-variant-numeric: tabular-nums; }}
/* chart cards: keyed st.container (vdcard-*) holding an HTML head and the Plotly chart */
[class*="st-key-vdcard"] {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:12px; padding:16px 16px 8px; gap:6px; min-width:0; }}
[class*="st-key-vdcard"] [data-testid="stPlotlyChart"] {{ overflow:visible; }}
[class*="st-key-vdcard"] [data-testid="stMarkdownContainer"] {{ margin-bottom:0 !important; }}
.vd-ch h4 {{ margin:0 !important; padding:0 !important; font-size:18px !important; line-height:24px; font-weight:600; letter-spacing:.06em; color:{c['text']}; }}
.vd-ch {{ padding-bottom:2px; }}
.vd-ch .vd-chs {{ margin:2px 0 0; color:{c['muted']}; font-size:12px; line-height:18px; }}
/* custom components */
.vd-num {{ font-variant-numeric: tabular-nums; }}
.vd-topbar {{ display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:6px 16px; margin:0 0 14px; }}
.vd-brand {{ font-family:{FONT_DISPLAY}; font-weight:700; font-size:28px; letter-spacing:.06em; text-transform:uppercase;
   color:{c['text']}; display:flex; align-items:center; gap:12px; }}
.vd-brand:before {{ content:""; width:4px; height:24px; background:{c['accent']}; border-radius:2px; }}
.vd-meta {{ color:{c['muted']}; font-size:13px; font-variant-numeric:tabular-nums; text-align:right; }}
.vd-chip {{ display:inline-flex; align-items:center; gap:6px; height:24px; padding:0 10px; border-radius:999px;
   background:{c['surface2']}; border:1px solid {c['border']}; color:{c['text2']}; font-size:12px; font-weight:500;
   white-space:nowrap; }}
.vd-chip .mono {{ width:18px; height:18px; border-radius:50%; display:inline-flex; align-items:center; justify-content:center;
   font-family:{FONT_DISPLAY}; font-weight:700; font-size:10px; color:{c['text']}; margin-left:-6px; }}
.vd-chip.sample {{ background:{c['notice_bg']}; border-color:{c['notice_border']}; color:{c['notice_border']};
   font-weight:600; letter-spacing:.06em; }}
.vd-banner {{ background:{c['notice_bg']}; border-left:4px solid {c['notice_border']}; border-radius:8px;
   padding:10px 14px; color:{c['text']}; font-size:14px; margin-bottom:16px; }}
.vd-banner b {{ color:{c['notice_border']}; }}
.vd-banner code {{ font-family:{FONT_MONO}; background:{c['surface2']}; color:{c['text']}; padding:1px 6px; border-radius:4px; }}
.vd-card {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:12px; }}
.vd-profile {{ position:relative; overflow:hidden; padding:20px 24px 0; margin-bottom:14px; }}
.vd-profile:before {{ content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background:var(--pc); }}
.vd-prow {{ display:flex; align-items:center; gap:18px; flex-wrap:wrap; }}
.vd-avatar {{ width:64px; height:64px; border-radius:8px; display:flex; align-items:center; justify-content:center;
   font-family:{FONT_DISPLAY}; font-weight:700; font-size:28px; }}
.vd-pname {{ font-family:{FONT_DISPLAY}; font-weight:700; font-size:34px; line-height:1; color:{c['text']}; text-transform:uppercase; letter-spacing:.03em; }}
.vd-pname .tag {{ color:{c['muted']}; font-weight:500; font-size:22px; margin-left:4px; text-transform:none; }}
.vd-chips {{ display:flex; gap:6px; flex-wrap:wrap; margin-top:8px; }}
.vd-pright {{ margin-left:auto; display:flex; gap:6px; flex-wrap:wrap; }}
.vd-strip {{ display:grid; grid-template-columns:repeat(4,1fr); border-top:1px solid {c['border']}; margin:18px -24px 0; }}
.vd-strip > div {{ padding:12px 24px; border-right:1px solid {c['border']}; }}
.vd-strip > div:last-child {{ border-right:0; }}
.vd-strip .l {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:{c['muted']}; }}
.vd-strip .v {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:24px; color:{c['text']}; font-variant-numeric:tabular-nums; }}
.vd-dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-left:6px; vertical-align:middle; }}
.vd-grid {{ display:grid; gap:12px; margin-bottom:14px; }}
.vd-g3 {{ grid-template-columns:repeat(3,minmax(0,1fr)); }}
.vd-g4 {{ grid-template-columns:repeat(4,minmax(0,1fr)); }}
.vd-hero {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:12px; padding:18px 20px; }}
.vd-hero .top {{ display:flex; align-items:center; gap:6px; }}
.vd-hero .row {{ display:flex; align-items:flex-end; justify-content:space-between; gap:8px; margin:6px 0 0; }}
.vd-meter {{ margin-top:12px; }}
.vd-meter .lab {{ display:flex; flex-wrap:wrap; justify-content:space-between; gap:0 8px; font-size:12px; color:{c['text2']}; margin-bottom:5px; }}
.vd-meter .lab span {{ white-space:nowrap; }}
.vd-meter .lab span:last-child {{ font-variant-numeric:tabular-nums; color:{c['muted']}; }}
.vd-nopct {{ font-family:{FONT_BODY}; font-weight:400; font-size:11px; letter-spacing:0; text-transform:none; color:{c['muted']}; margin-left:6px; }}
.vd-label {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:13px; letter-spacing:.08em; text-transform:uppercase; color:{c['muted']}; }}
.vd-hero .v {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:56px; line-height:1; margin:0; font-variant-numeric:tabular-nums; }}
.vd-hero .v small {{ font-size:18px; color:{c['muted']}; margin-left:4px; }}
.vd-bar {{ position:relative; height:6px; border-radius:4px; background:{c['surface2']}; overflow:hidden; }}
.vd-bar i {{ position:absolute; left:0; top:0; bottom:0; border-radius:4px; }}
.vd-bar b {{ position:absolute; top:0; bottom:0; width:1px; background:{c['border_strong']}; }}
.vd-hero .sub {{ color:{c['muted']}; font-size:12px; margin-top:8px; }}
.vd-badge {{ display:inline-flex; align-items:center; height:20px; padding:0 8px; border-radius:999px; font-size:11px;
   font-weight:600; font-family:{FONT_BODY}; white-space:nowrap; font-variant-numeric:tabular-nums; }}
.vd-badge.low {{ border:1px dashed {c['border_strong']}; }}
.vd-tile {{ background:{c['surface']}; border:1px solid {c['border']}; border-radius:8px; padding:14px 16px; min-height:104px; }}
.vd-tile:hover {{ background:{c['surface2']}; }}
.vd-tile .v {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:34px; line-height:1.1; color:{c['text']};
   font-variant-numeric:tabular-nums; margin:6px 0 8px; }}
.vd-tile .v small {{ font-size:16px; color:{c['muted']}; margin-left:3px; font-weight:500; }}
.vd-tile .s {{ color:{c['muted']}; font-size:12px; white-space:nowrap; }}
.vd-tile .row {{ display:flex; flex-wrap:wrap; align-items:center; gap:4px 6px; }}
.vd-tile .row .vd-proxy {{ margin-left:0; }}
.vd-proxy {{ font-size:10px; border:1px solid {c['muted']}; color:{c['muted']}; border-radius:4px; padding:0 4px;
   margin-left:6px; letter-spacing:.06em; font-family:{FONT_BODY}; vertical-align:1px; }}
.vd-sec {{ display:flex; align-items:center; gap:10px; margin:26px 0 10px; }}
.vd-sec:before {{ content:""; width:4px; height:20px; background:{c['accent']}; border-radius:2px; }}
.vd-sec h3 {{ margin:0 !important; padding:0 !important; font-size:22px !important; font-weight:700; color:{c['text']}; }}
.vd-sec .r {{ margin-left:auto; color:{c['muted']}; font-size:13px; }}
.vd-caption {{ color:{c['muted']}; font-size:12px; margin:-2px 0 12px; }}
.vd-mh {{ display:flex; flex-direction:column; gap:6px; }}
.vd-mrow, .vd-mhead {{ display:grid; grid-template-columns: 138px minmax(120px,1fr) 112px 112px repeat(3,56px);
   align-items:center; gap:12px; padding:0 16px; }}
.vd-mhead {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:12px; letter-spacing:.08em; text-transform:uppercase;
   color:{c['muted']}; padding-bottom:2px; }}
.vd-mrow {{ min-height:60px; background:{c['surface']}; border:1px solid {c['border']}; border-left-width:4px; border-radius:8px; }}
.vd-mrow.W {{ border-left-color:{c['win']}; background:linear-gradient(90deg,{c['win_soft']},{c['surface']} 45%); }}
.vd-mrow.L {{ border-left-color:{c['loss']}; background:linear-gradient(90deg,{c['loss_soft']},{c['surface']} 45%); }}
.vd-mrow.D {{ border-left-color:{c['draw']}; }}
.vd-res {{ white-space:nowrap; display:flex; align-items:center; gap:10px; }}
.vd-wl {{ width:22px; height:22px; border-radius:4px; display:inline-flex; align-items:center; justify-content:center;
   font-family:{FONT_DISPLAY}; font-weight:700; font-size:14px; color:{c['bg0']}; }}
.vd-score {{ white-space:nowrap; font-family:{FONT_DISPLAY}; font-weight:600; font-size:24px; color:{c['text']}; font-variant-numeric:tabular-nums; }}
.vd-score span {{ color:{c['muted']}; }}
.vd-map {{ display:flex; align-items:center; gap:10px; min-width:0; }}
.vd-map .sq {{ width:34px; height:34px; border-radius:6px; display:flex; align-items:center; justify-content:center;
   font-family:{FONT_DISPLAY}; font-weight:700; font-size:14px; color:{c['text']}; flex:none; }}
.vd-map .n {{ color:{c['text']}; font-weight:600; font-size:14px; }}
.vd-map .d {{ color:{c['muted']}; font-size:12px; white-space:nowrap; }}
.vd-kda {{ font-variant-numeric:tabular-nums; font-size:15px; color:{c['text']}; font-weight:500; }}
.vd-kda .sub {{ display:block; font-size:12px; color:{c['muted']}; font-weight:400; }}
.vd-kda .mob {{ display:none; font-size:12px; color:{c['muted']}; font-weight:400; }}
.vd-r {{ text-align:right; font-variant-numeric:tabular-nums; font-size:14px; color:{c['text2']}; }}
.vd-mhead .vd-r {{ font-size:12px; color:{c['muted']}; }}
.vd-r.b {{ color:{c['text']}; font-weight:600; }}
.vd-more {{ color:{c['muted']}; font-size:12px; margin-top:6px; }}
/* designed tables (roster, model check) */
.vd-tscroll {{ position:relative; }}
.vd-twrap {{ overflow-x:auto; background:{c['surface']}; border:1px solid {c['border']}; border-radius:12px; margin-bottom:8px; }}
.vd-twrap table {{ border-collapse:collapse; width:100%; font-size:13px; line-height:20px; margin:0; border:0; }}
.vd-twrap th {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:12px; letter-spacing:.06em; text-transform:uppercase;
   color:{c['muted']}; background:{c['surface2']}; padding:10px 10px; text-align:left; white-space:nowrap;
   border:0; border-bottom:1px solid {c['border']}; }}
.vd-twrap td {{ padding:9px 10px; border:0; border-bottom:1px solid {c['border']}; color:{c['text2']}; white-space:nowrap; }}
.vd-twrap tbody tr:last-child td {{ border-bottom:0; }}
.vd-twrap tbody tr:hover td {{ background:{c['surface2']}; }}
.vd-twrap th.n, .vd-twrap td.n {{ text-align:right; font-variant-numeric:tabular-nums; }}
.vd-twrap td.best {{ color:{c['text']}; font-weight:600; }}
.vd-twrap .pn {{ display:inline-flex; align-items:center; gap:8px; color:{c['text']}; font-weight:600; }}
.vd-twrap .dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; }}
.vd-twrap .rsub {{ display:block; font-size:11px; line-height:14px; color:{c['muted']}; padding-left:17px; }}
.vd-twrap .msub {{ display:none; font-size:11px; line-height:14px; color:{c['muted']}; }}
.vd-rho {{ display:inline-flex; align-items:center; gap:8px; justify-content:flex-end; }}
.vd-ubar {{ width:80px; height:4px; border-radius:2px; background:{c['surface2']}; overflow:hidden; }}
.vd-ubar i {{ display:block; height:100%; border-radius:2px; }}
.vd-verdict {{ display:inline-block; font-size:11px; font-weight:600; line-height:14px; padding:2px 9px; border-radius:999px;
   text-transform:uppercase; letter-spacing:.06em; }}
@media (max-width: 900px) {{
  .vd-g4 {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
  .vd-g3 {{ grid-template-columns:1fr; }}
  .vd-strip {{ grid-template-columns:repeat(2,1fr); }}
  .vd-mrow, .vd-mhead {{ grid-template-columns: 120px 1fr 100px; }}
  .vd-mrow > .hide-sm, .vd-mhead > .hide-sm {{ display:none; }}
}}
@media (max-width: 640px) {{
  .block-container {{ padding-left:1rem; padding-right:1rem; }}
  .vd-brand {{ font-size:24px; }}
  .vd-meta {{ text-align:left; width:100%; }}
  .vd-mhead {{ display:none; }}
  .vd-mrow {{ grid-template-columns:auto 1fr; grid-template-areas:"res map" "kda kda"; row-gap:6px; padding:10px 12px; }}
  .vd-mrow .vd-res {{ grid-area:res; }}
  .vd-mrow .vd-map {{ grid-area:map; }}
  .vd-mrow .vd-kda {{ grid-area:kda; display:flex; flex-wrap:wrap; gap:4px 14px; align-items:baseline; }}
  .vd-mrow .vd-kda .sub {{ display:inline; }}
  .vd-mrow .vd-kda .mob {{ display:inline; }}
  .vd-score {{ font-size:22px; }}
  .vd-twrap th.hide-m, .vd-twrap td.hide-m {{ display:none; }}
  .vd-twrap th {{ white-space:normal; padding:8px; }}
  .vd-twrap td {{ padding:8px; }}
  .vd-twrap td:first-child {{ white-space:normal; }}
  .vd-ubar {{ width:44px; }}
  .vd-rho {{ gap:6px; }}
  .vd-strip > div {{ padding:10px 16px; }}
  .vd-strip > div:nth-child(2n) {{ border-right:0; }}
  .vd-strip > div:nth-child(n+3) {{ border-top:1px solid {c['border']}; }}
  .vd-twrap .msub {{ display:block; }}
  .vd-twrap .rsub {{ display:none; }}
}}
@media (prefers-reduced-motion: reduce) {{ * {{ transition:none !important; }} }}
</style>"""


# ---------- small pieces ----------

def badge(pct) -> str:
    if _nan(pct):
        return ""
    name, col = tier(pct)
    txt = _e(badge_text(pct))
    if pct < 25:
        return f'<span class="vd-badge low" style="color:{col}" title="{name}">{txt}</span>'
    if pct < 50:
        return f'<span class="vd-badge" style="color:{col}" title="{name}">{txt}</span>'
    return (f'<span class="vd-badge" style="color:{col};background:{_rgba(col, .14)};'
            f'border:1px solid {_rgba(col, .4)}" title="{name}">{txt}</span>')


def agent_chip(agent: str) -> str:
    col = _hue(agent)
    return (f'<span class="vd-chip"><span class="mono" style="background:{_rgba(col, .3)}">'
            f'{_e(initials(agent))}</span>{_e(agent)}</span>')


def role_chip(role: str) -> str:
    return f'<span class="vd-chip">{ROLE_GLYPH.get(role, "◇")} {_e(role)}</span>'


def chip(text: str, cls: str = "") -> str:
    return f'<span class="vd-chip {cls}">{_e(text)}</span>'


def section(title: str, right: str = "") -> str:
    r = f'<span class="r">{_e(right)}</span>' if right else ""
    return f'<div class="vd-sec"><h3>{_e(title)}</h3>{r}</div>'


def caption(text: str) -> str:
    return f'<div class="vd-caption">{_e(text)}</div>'


# ---------- page blocks ----------

def topbar(meta: str, synthetic: bool) -> str:
    sample = chip("SAMPLE", "sample") if synthetic else ""
    return (f'<div class="vd-topbar"><div class="vd-brand">valdash{sample}</div>'
            f'<div class="vd-meta">{_e(meta)}</div></div>')


def sample_banner() -> str:
    return ('<div class="vd-banner" role="note">⚠ <b>Sample data</b> — synthetic matches with planted player traits. '
            'Fetch your own with <code>valdash fetch NAME#TAG</code>.</div>')


def profile_header(p: pd.Series, color: str, n_matches: int) -> str:
    tag = f'<span class="tag">#{_e(p["tag"])}</span>' if not _nan(p.get("tag")) and str(p.get("tag")) else ""
    chips = "".join([agent_chip(p["agent"]), role_chip(p["role"]),
                     chip(f'{int(p["rounds"])} rounds'), chip(f"{n_matches} matches")])
    right = chip("Focus player") if bool(p.get("is_focus")) else ""
    right += chip("All matches")

    def head(label, val, pct):
        if _nan(pct):
            return (f'<div><div class="l">{_e(label)}<span class="vd-nopct">no percentile</span></div>'
                    f'<div class="v">{_e(val)}</div></div>')
        dot = f'<span class="vd-dot" style="background:{tier(pct)[1]}" title="{_e(badge_text(pct))}"></span>'
        return f'<div><div class="l">{_e(label)}{dot}</div><div class="v">{_e(val)}</div></div>'

    strip = "".join([
        head("K/D", f'{p["kd"]:.2f}', float("nan")),
        head("ADR", f'{p["adr"]:.1f}', p.get("pct_adr")),
        head("KAST", f'{p["kast"]:.1%}', p.get("pct_kast")),
        head("HS% (shrunk)", f'{p["hs_pct_shrunk"]:.1%}', p.get("pct_hs_pct_shrunk")),
    ])
    return (f'<div class="vd-card vd-profile" style="--pc:{color}"><div class="vd-prow">'
            f'<div class="vd-avatar" style="background:{_rgba(color, .18)};color:{color}">{_e(initials(p["name"]))}</div>'
            f'<div><div class="vd-pname">{_e(p["name"])}{tag}</div><div class="vd-chips">{chips}</div></div>'
            f'<div class="vd-pright">{right}</div></div><div class="vd-strip">{strip}</div></div>')


def pct_bar(pct) -> str:
    if _nan(pct):
        return '<div class="vd-bar"></div>'
    col = tier(pct)[1]
    ticks = "".join(f'<b style="left:{t}%"></b>' for t in (25, 50, 75))
    return (f'<div class="vd-bar" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct:.0f}">'
            f'<i style="width:{max(2, min(100, pct)):.0f}%;background:{col}"></i>{ticks}</div>')


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def hero_cards(scores: list[tuple]) -> str:
    """Composite score cards, same anatomy as the static report.

    Each item is ``(label, value, sub)`` or ``(label, value, sub, proxy)``; ``proxy=True`` adds the PROXY chip.
    """
    out = []
    for item in scores:
        label, val, sub = item[:3]
        proxy = '<span class="vd-proxy">PROXY</span>' if len(item) > 3 and item[3] else ""
        col = C["muted"] if _nan(val) else tier(val)[1]
        v = "—" if _nan(val) else f"{val:.0f}"
        lab = ("no percentile" if _nan(val)
               else f"{_ordinal(int(round(val)))} pct · {_e(badge_text(val))}")
        out.append(f'<div class="vd-hero"><div class="top"><span class="vd-label">{_e(label)}</span>{proxy}</div>'
                   f'<div class="row"><div class="v" style="color:{col}">{v}<small>/100</small></div>{badge(val)}</div>'
                   f'<div class="vd-meter"><div class="lab"><span>Composite percentile</span><span>{lab}</span></div>'
                   f'{pct_bar(val)}</div><div class="sub">{_e(sub)}</div></div>')
    return f'<div class="vd-grid vd-g3">{"".join(out)}</div>'


def stat_tiles(tiles: list[dict]) -> str:
    out = []
    for t in tiles:
        proxy = '<span class="vd-proxy">PROXY</span>' if t.get("proxy") else ""
        unit = f'<small>{_e(t["unit"])}</small>' if t.get("unit") else ""
        pct = t.get("pct")
        b = badge(pct) if not _nan(pct) else ("" if t.get("sub") else '<span class="s">no percentile</span>')
        sub = f' <span class="s">{_e(t["sub"])}</span>' if t.get("sub") else ""
        title = f' title="{_e(t["help"])}"' if t.get("help") else ""
        out.append(f'<div class="vd-tile"{title}><div class="vd-label">{_e(t["label"])}</div>'
                   f'<div class="v">{_e(t["value"])}{unit}</div><div class="row">{b}{proxy}{sub}</div></div>')
    return f'<div class="vd-grid vd-g4">{"".join(out)}</div>'


def match_history(rows: pd.DataFrame, limit: int | None = None) -> str:
    """rows: res.trend filtered to one player, newest first."""
    head = ('<div class="vd-mhead"><div>Result</div><div>Map</div><div class="hide-sm">Agent</div>'
            '<div>K / D / A</div><div class="vd-r hide-sm">ADR</div><div class="vd-r hide-sm">HS%</div>'
            '<div class="vd-r hide-sm">KAST</div></div>')
    body = []
    shown = rows if limit is None else rows.head(limit)
    for r in shown.itertuples():
        fr, orr = int(r.focus_rounds), int(r.opp_rounds)
        res = "W" if fr > orr else ("L" if fr < orr else "D")
        col = {"W": C["win"], "L": C["loss"], "D": C["draw"]}[res]
        word = {"W": "Win", "L": "Loss", "D": "Draw"}[res]
        kd = r.kills / r.deaths if r.deaths else float(r.kills)
        mcol = _hue(r.map)
        date = pd.Timestamp(r.started_at).strftime("%b %d, %Y")
        body.append(
            f'<div class="vd-mrow {res}" aria-label="{word}, {fr} to {orr}, {_e(r.map)}">'
            f'<div class="vd-res"><span class="vd-wl" style="background:{col}">{res}</span>'
            f'<span class="vd-score">{fr}<span> – {orr}</span></span></div>'
            f'<div class="vd-map"><span class="sq" style="background:{_rgba(mcol, .28)}">{_e(str(r.map)[:2].upper())}</span>'
            f'<div><div class="n">{_e(r.map)}</div><div class="d">{_e(date)}</div></div></div>'
            f'<div class="hide-sm">{agent_chip(r.agent)}</div>'
            f'<div class="vd-kda">{int(r.kills)} / {int(r.deaths)} / {int(r.assists)}'
            f'<span class="sub">{kd:.2f} K/D</span><span class="mob">ADR {r.adr:.0f}</span>'
            f'<span class="mob">HS {"—" if _nan(r.hs_pct) else f"{r.hs_pct:.0%}"}</span></div>'
            f'<div class="vd-r b hide-sm">{r.adr:.0f}</div>'
            f'<div class="vd-r hide-sm">{"—" if _nan(r.hs_pct) else f"{r.hs_pct:.0%}"}</div>'
            f'<div class="vd-r hide-sm">{"—" if _nan(r.kast) else f"{r.kast:.0%}"}</div></div>')
    return f'<div class="vd-mh">{head}{"".join(body)}</div>'


# ---------- chart cards ----------

def chart_head(title: str, sub: str = "") -> str:
    """Short card title + caption rendered as HTML above a chart (instead of a long Plotly title)."""
    p = f'<div class="vd-chs">{_e(sub)}</div>' if sub else ""
    return f'<div class="vd-ch"><h4>{_e(title)}</h4>{p}</div>'


def prep_fig(fig, legend: bool = True):
    """Drop the Plotly title (the card head carries it) and size the top margin for legend/subplot titles only."""
    if not legend:
        fig.update_layout(showlegend=False)
    shown = [t for t in fig.data if t.showlegend is not False and t.name]
    has_legend = fig.layout.showlegend is not False and len(shown) > 1
    sub_titles = any(getattr(a, "yref", "") == "paper" and (a.y or 0) >= 1 for a in fig.layout.annotations or [])
    fig.update_layout(title=None, margin=dict(t=10 + (34 if has_legend else 0) + (26 if sub_titles else 0)))
    return fig


# ---------- tables ----------

def _table(head: str, body: str, caption_: str = "") -> str:
    cap = f'<div class="vd-caption" style="margin-top:4px">{_e(caption_)}</div>' if caption_ else ""
    return (f'<div class="vd-tscroll"><div class="vd-twrap">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></div>{cap}')


def roster_table(sq: pd.DataFrame, colors: dict) -> str:
    """Squad roster: colour dot per player, agent/role chips, best value per column in bold."""
    def pc(v):
        return "—" if _nan(v) else f"{v * 100:.1f}"
    cols = [("kd", "K/D", lambda v: f"{v:.2f}", True, False),
            ("adr", "ADR", lambda v: f"{v:.1f}", True, False), ("hs_pct_shrunk", "HS% (shrunk)", pc, True, False),
            ("kast", "KAST %", pc, True, False), ("esr", "Opening win %", pc, True, True),
            ("traded_death_pct", "Traded %", pc, True, True), ("isolated_death_pct", "Isolated %", pc, False, True)]
    # bold the best value per column (skipped when every player ties)
    best = {c: (sq[c].max() if hi else sq[c].min()) if sq[c].nunique() > 1 else None for c, _, _, hi, _ in cols}
    head = ('<th>Player</th><th class="hide-m">Agent</th>'
            + "".join(f'<th class="n{" hide-m" if hm else ""}">{_e(lbl)}</th>' for _, lbl, _, _, hm in cols))
    body = ""
    for _, r in sq.iterrows():
        cells = "".join(
            f'<td class="n{" best" if best[c] is not None and not _nan(r[c]) and r[c] == best[c] else ""}{" hide-m" if hm else ""}">{_e(f(r[c]))}</td>'
            for c, _, f, _, hm in cols)
        body += (f'<tr><td><span class="pn"><span class="dot" style="background:{colors.get(r["name"], C["muted"])}"></span>'
                 f'{_e(r["name"])}</span><span class="rsub">{ROLE_GLYPH.get(r["role"], "◇")} {_e(r["role"])}</span>'
                 f'<span class="msub">{_e(r["agent"])} · {_e(r["role"])}</span></td>'
                 f'<td class="hide-m">{agent_chip(r["agent"])}</td>{cells}</tr>')
    return _table(head, body, "Best value in each column in bold. HS% is shrunk toward the population mean (hit placement, "
                              "not hits per shot). Isolated % is better when lower.")


def validation_table(v: pd.DataFrame) -> str:
    """Model check: signed agreement bar, raw rho, verdict pill (no red/green)."""
    body = ""
    for _, r in v.iterrows():
        a = float(r.aligned_rho)
        vc = str(r.verdict)
        col = VERDICT.get(vc, C["draw"])
        border = "dashed" if vc == "weak" else "solid"
        body += (f'<tr><td style="color:{C["text"]}">{_e(r.metric)}<span class="msub">{_e(r.trait)}</span></td>'
                 f'<td class="hide-m">{_e(r.trait)}</td>'
                 f'<td class="n"><span class="vd-rho"><span class="vd-ubar"><i style="width:{max(0.0, a) * 100:.0f}%;'
                 f'background:{col}"></i></span>{a:+.2f}</span></td><td class="n hide-m">{float(r.rho):+.2f}</td>'
                 f'<td><span class="vd-verdict" style="color:{col};border:1px {border} {col}">{_e(vc)}</span></td></tr>')
    head = ('<th>Metric</th><th class="hide-m">Planted trait</th><th class="n">Agreement (<span style="text-transform:none">ρ</span>, signed)</th>'
            '<th class="n hide-m">Raw <span style="text-transform:none">ρ</span></th><th>Verdict</th>')
    return _table(head, body, "Verdict: strong ≥ 0.6, moderate ≥ 0.3, weak below. Tests the metrics against the "
                              "simulator's assumptions, not real players.")
