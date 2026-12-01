"""Streamlit dashboard: `streamlit run app.py`"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from valdash import figures as F
from valdash import st_ui as U
from valdash.pipeline import build
from valdash.theme import SERIES

st.set_page_config(page_title="valdash · squad performance", layout="wide")
st.markdown(U.css(), unsafe_allow_html=True)


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def card(key: str, fig, title: str, sub: str = "", legend: bool = True, parent=None) -> None:
    """Chart card: short HTML title + caption above the Plotly chart (no long in-chart titles to clip)."""
    with (parent or st).container(key=f"vdcard-{key}"):
        html(U.chart_head(title, sub))
        st.plotly_chart(U.prep_fig(fig, legend), width="stretch", theme=None, key=f"chart-{key}")


@st.cache_data(show_spinner="Crunching matches…")
def load(data_dir: str, window: int, n_files: int):
    return build(data_dir, trade_window_ms=window)


with st.sidebar:
    st.header("Settings")
    data_dir = st.text_input("Data folder", "data")
    window = st.select_slider("Trade window (ms)", [2000, 3000, 4000, 5000, 6000], value=5000,
                              help="THESPIKE uses 5 s; awpy uses 3 s for KAST.")
    raw = Path(data_dir) / "raw"
    n_files = len(list(raw.glob("*.json"))) if raw.exists() else 0
    st.caption(f"{n_files} match files in `{raw}`")

if n_files == 0:
    st.error("No match files found. Run `valdash synth` for sample data or `valdash fetch NAME#TAG` for your own matches.")
    st.stop()

try:
    res = load(data_dir, window, n_files)
except Exception as e:  # noqa: BLE001
    st.error(f"Could not build the dashboard: {e}")
    st.stop()

sq = res.squad_players
colors = {p: SERIES[i % len(SERIES)] for i, p in enumerate(sq.puuid)}
names = dict(zip(sq.puuid, sq.name))
focus_puuid = res.focus.get("puuid")
order = list(sq.puuid)
default_idx = order.index(focus_puuid) if focus_puuid in order else 0

with st.sidebar:
    st.header("Player")
    puuid = st.selectbox("Player", order, index=default_idx, key="player", label_visibility="collapsed",
                         format_func=lambda p: f"{names[p]}  ·  {sq.set_index('puuid').at[p, 'agent']}"
                         + ("  (focus)" if p == focus_puuid else ""))
    st.caption("Squad = focus player plus teammates in at least 30% of matches.")

p = sq.set_index("puuid").loc[puuid]
color = colors[puuid]
synthetic = res.focus.get("source") == "synthetic"
matches = res.tables["matches"]
hist = res.trend[res.trend.puuid == puuid].sort_values("started_at", ascending=False)

# ---------- header ----------
html(U.topbar(f"{len(matches)} matches · {int(p['rounds'])} rounds · trade window {window} ms", synthetic))
if synthetic:
    html(U.sample_banner())
html(U.profile_header(p, color, len(hist)))

# ---------- scores ----------
html(U.hero_cards([
    ("Aim", p["score_aim"], "Shrunk HS% and ADR"),
    ("Engagement speed", p["score_speed"], "Proxy, not reaction time", True),
    ("Coordination", p["score_coord"], "Trades, spacing, assists"),
]))
html(U.caption("Scores are equal-weight composites of percentiles against every player in the data. "
               "The weighting is a design choice, not a standard."))

# ---------- stat tiles ----------
html(U.section("Overview", f"n = {int(p['rounds'])} rounds"))
html(U.stat_tiles([
    dict(label="ADR", value=f"{p['adr']:.1f}", pct=p.get("pct_adr"), help="Average damage per round"),
    dict(label="K/D", value=f"{p['kd']:.2f}", sub=f"{int(p['kills'])} K · {int(p['deaths'])} D · no percentile"),
    dict(label="KAST", value=f"{p['kast'] * 100:.1f}", unit="%", pct=p.get("pct_kast"),
         help="Rounds with a kill, assist, survival or traded death"),
    dict(label="HS% (shrunk)", value=f"{p['hs_pct_shrunk'] * 100:.1f}", unit="%", pct=p.get("pct_hs_pct_shrunk"),
         sub=f"raw {p['hs_pct']:.1%}", help="Hit placement, not hits per shot; shrunk toward the population mean"),
    dict(label="Opening duel win", value=f"{p['esr'] * 100:.1f}", unit="%", pct=p.get("pct_esr"),
         sub=f"FK {int(p['fk'])} · FD {int(p['fd'])}"),
    dict(label="Duel conversion", value=f"{p['duel_win_pct'] * 100:.1f}", unit="%", pct=p.get("pct_duel_win_pct"),
         proxy=True, sub=f"n = {int(p['duels'])}", help="Engagement speed proxy, not reaction time"),
    dict(label="Traded deaths", value=f"{p['traded_death_pct'] * 100:.1f}", unit="%",
         pct=p.get("pct_traded_death_pct"), help=f"Deaths avenged by a teammate within {window} ms"),
    dict(label="Isolated deaths", value=f"{p['isolated_death_pct'] * 100:.1f}", unit="%",
         pct=p.get("pct_isolated_death_pct"),
         help="No living teammate within 1500 units. Lower is better (percentile already flipped)"),
]))

# ---------- match history ----------
html(U.section("Match history", f"{len(hist)} matches · {int(hist.won.sum())} W – {int((~hist.won).sum())} L"))
html(U.match_history(hist, limit=5))
if len(hist) > 5:
    with st.expander(f"Show all {len(hist)} matches"):
        html(U.match_history(hist.iloc[5:]))

# ---------- deep dives ----------
html(U.section("Squad breakdown"))
tabs = st.tabs(["Squad", "Accuracy", "Engagement speed", "Coordination", "Round timeline", "Model check"])
with tabs[0]:
    team = res.team.set_index("metric")
    kpis = [("Round win %", "Round win"), ("Attack win %", "Attack win"), ("Defense win %", "Defense win"),
            ("5v4 conversion", "5v4 conversion"), ("4v5 conversion", "4v5 conversion"),
            ("Clutch (1vX) win %", "Clutch win"), ("Post-plant win %", "Post-plant win"), ("Retake win %", "Retake win")]
    html(U.stat_tiles([
        dict(label=lbl, value="—" if team.at[m, "value"] != team.at[m, "value"] else f"{team.at[m, 'value'] * 100:.1f}",
             unit="%", sub=f"{int(team.at[m, 'wins'])} of {int(team.at[m, 'rounds'])} rounds", help=str(team.at[m, "note"]))
        for m, lbl in kpis if m in team.index]))
    card("scores", F.profile_scores(res), "Composite scores",
         "Equal-weight composites of percentiles; the weights are a design choice, not a standard.")
    html(U.section("Roster", f"{len(sq)} players"))
    html(U.roster_table(sq, F.colors(res)))
with tabs[1]:
    html(U.caption("Accuracy — hit placement, not hits per shot. No API reports shots fired."))
    a, b = st.columns(2)
    card("hits", F.hit_split(res), "Hit placement", "Share of hits to head, body and legs; 95% Wilson CI for HS%.", parent=a)
    card("trend", F.hs_trend(res), "Headshot %, rolling 5 matches", "Each point needs at least 3 matches in its window.", parent=b)
    card("weapons", F.weapon_hs(res), "HS% by weapon",
         "Approximation: damage rows don't name the weapon. Bars are 95% CIs.", parent=a)
    card("field", F.aim_scatter(res), "Aim against the field",
         f"Grey: other players with ≥{res.settings['min_rounds']} rounds.", parent=b)
with tabs[2]:
    html(U.section("Engagement speed (proxy, not reaction time)"))
    html(U.caption("Proxies only. Match data has no reaction-time field; peeker's advantage (≈71–141 ms) swamps the "
                   "20–50 ms gaps that decide duels."))
    a, b = st.columns(2)
    card("duels", F.duels(res), "Opening duels and duel conversion", "Dotted line: 50%.", parent=a)
    card("refrag", F.refrag_ecdf(res), "Refrag latency",
         "Proxy: mixes reaction with positioning. Curves further left trade faster.", parent=b)
with tabs[3]:
    html(U.caption(f"Trade window {window} ms. Positions are only recorded at kills, plants and defuses."))
    a, b = st.columns(2)
    card("situations", F.situations(res), "Situational win rates", "Light ticks: published pro references.", parent=a)
    card("spacing", F.spacing(res), "Spacing vs. trades",
         f"Deaths traded within {window / 1000:.0f} s, by distance to the nearest living teammate.", parent=b)
    card("kast", F.kast_roles(res), "KAST vs. role range", "Grey bands: pro KAST range for the role (esports.net).", parent=a)
    card("assists", F.assist_heatmap(res), "Who sets up whom", "Rows assist, columns get the kill.", parent=b)
with tabs[4]:
    m = matches.sort_values("started_at", ascending=False)
    labels = {r.match_id: f"{r.started_at:%Y-%m-%d} · {r.map} · {r.focus_rounds}–{r.opp_rounds}"
              + (" W" if r.focus_rounds > r.opp_rounds else " L" if r.focus_rounds < r.opp_rounds else " D")
              for r in m.itertuples()}
    pick = st.selectbox("Match", list(labels), format_func=labels.get)
    card("timeline", F.round_timeline(res, pick), "Round timeline",
         "Filled dots: squad kills in the killer's colour (bigger = first blood). Hollow: squad deaths. "
         "Rings: trades. Grey bars: plants.")
with tabs[5]:
    if res.validation is None:
        st.info("The model check needs planted traits, so it only runs on synthetic data.")
    else:
        html(U.chip("Synthetic validation", "sample"))
        html(U.caption("Do the proxies measure what they claim? Spearman correlation of each metric with the trait "
                       "planted in the simulator, signed so higher = agreement."))
        html(U.validation_table(res.validation))

st.caption("Not affiliated with Riot Games. VALORANT is a trademark of Riot Games, Inc.")
