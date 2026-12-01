"""Streamlit dashboard: `streamlit run app.py`"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from valdash import figures as F
from valdash.pipeline import build

st.set_page_config(page_title="VALORANT squad performance", layout="wide")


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

st.title("VALORANT squad performance")
if res.focus.get("source") == "synthetic":
    st.warning("Sample data: synthetic matches with planted player traits. Fetch your own with `valdash fetch`.")

team = res.team.set_index("metric")
cols = st.columns(4)
for c, m in zip(cols, ["Round win %", "5v4 conversion", "Traded-death %", "Clutch (1vX) win %"]):
    r = team.loc[m]
    c.metric(m, f"{r.value:.1%}" if r.value == r.value else "—", f"{r.wins} of {r.rounds}", delta_color="off")

tabs = st.tabs(["Profiles", "Accuracy", "Engagement speed", "Coordination", "Round timeline", "Model check"])
with tabs[0]:
    st.plotly_chart(F.profile_scores(res), width="stretch")
    sq = res.squad_players
    st.dataframe(sq[["name", "agent", "role", "rounds", "kd", "adr", "hs_pct", "hs_pct_shrunk", "kast", "esr",
                     "duel_win_pct", "traded_death_pct", "isolated_death_pct", "assists_pr"]],
                 hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.3f") for c in
                                ["hs_pct", "hs_pct_shrunk", "kast", "esr", "duel_win_pct", "traded_death_pct",
                                 "isolated_death_pct", "assists_pr", "kd"]})
with tabs[1]:
    st.caption("No API reports shots fired: this is hit placement, not hits per shot.")
    a, b = st.columns(2)
    a.plotly_chart(F.hit_split(res), width="stretch")
    b.plotly_chart(F.hs_trend(res), width="stretch")
    a.plotly_chart(F.weapon_hs(res), width="stretch")
    b.plotly_chart(F.aim_scatter(res), width="stretch")
with tabs[2]:
    st.caption("Proxies only. Match data has no reaction-time field; peeker's advantage (≈71–141 ms) swamps the "
               "20–50 ms gaps that decide duels.")
    a, b = st.columns(2)
    a.plotly_chart(F.duels(res), width="stretch")
    b.plotly_chart(F.refrag_ecdf(res), width="stretch")
with tabs[3]:
    a, b = st.columns(2)
    a.plotly_chart(F.situations(res), width="stretch")
    b.plotly_chart(F.spacing(res), width="stretch")
    a.plotly_chart(F.kast_roles(res), width="stretch")
    b.plotly_chart(F.assist_heatmap(res), width="stretch")
with tabs[4]:
    m = res.tables["matches"].sort_values("started_at", ascending=False)
    labels = {r.match_id: f"{r.started_at:%Y-%m-%d} · {r.map} · {r.focus_rounds}–{r.opp_rounds}" for r in m.itertuples()}
    pick = st.selectbox("Match", list(labels), format_func=labels.get)
    st.plotly_chart(F.round_timeline(res, pick), width="stretch")
with tabs[5]:
    if res.validation is None:
        st.info("The model check needs planted traits, so it only runs on synthetic data.")
    else:
        st.caption("Spearman correlation of each metric with the trait planted in the simulator (higher = agreement).")
        st.dataframe(res.validation, hide_index=True, width="stretch")
