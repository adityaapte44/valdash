"""Plotly figures shared by the Streamlit app and the static HTML report."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .pipeline import Results

PALETTE = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2", "#EECA3B", "#9D755D"]
MUTED = "#B8B8B8"
BAD = "#D64545"
PRO_REF = {"5v4 conversion": (0.71, 0.71, "Masters Berlin 2021"), "Clutch (1vX) win %": (0.20, 0.25, "top VCT players")}
ROLE_KAST = {"Duelist": (0.55, 0.65), "Initiator": (0.58, 0.67), "Sentinel": (0.68, 0.73), "Controller": (0.69, 0.74)}


def _layout(fig, title=None, height=360, **kw):
    kw.setdefault("margin", dict(l=10, r=10, t=50 if title else 20, b=10))
    fig.update_layout(title=title, height=height, template="plotly_white",
                      legend=dict(orientation="h", y=-0.15), font=dict(size=12), **kw)
    return fig


def colors(res: Results) -> dict:
    sq = res.squad_players
    return {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(sq["name"])}


def profile_scores(res: Results):
    sq = res.squad_players
    long = sq.melt(id_vars=["name"], value_vars=["score_aim", "score_speed", "score_coord"], var_name="score", value_name="pct")
    long["score"] = long.score.map({"score_aim": "Aim", "score_speed": "Engagement speed", "score_coord": "Coordination"})
    fig = px.bar(long, x="pct", y="name", color="score", orientation="h", barmode="group", text=long.pct.round(0),
                 color_discrete_sequence=PALETTE, labels={"pct": "Percentile vs. sample", "name": ""})
    fig.add_vline(x=50, line_dash="dot", line_color="gray")
    fig.update_xaxes(range=[0, 100])
    return _layout(fig, "Percentile scores (equal-weight composites; weights are a design choice)", 80 + 70 * len(sq))


def hit_split(res: Results):
    sq = res.squad_players
    fig = go.Figure()
    for col, lbl, c in [("hs_pct", "Head", PALETTE[0]), ("bs_pct", "Body", MUTED), ("ls_pct", "Legs", PALETTE[1])]:
        fig.add_bar(y=sq.name, x=sq[col], name=lbl, orientation="h", marker_color=c,
                    hovertemplate="%{y}: %{x:.1%} " + lbl.lower() + "<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    for _, r in sq.iterrows():
        fig.add_annotation(x=1.01, y=r["name"], xref="paper", showarrow=False, xanchor="left",
                           text=f"{r.hs_pct:.1%} ({r.hs_lo:.1%}–{r.hs_hi:.1%})")
    return _layout(fig, "Hit placement (share of hits; 95% Wilson CI for HS%)", 80 + 50 * len(sq),
                   **{"margin": dict(l=10, r=150, t=50, b=10)})


def hs_trend(res: Results):
    tr = res.trend
    fig = px.line(tr, x="match_no", y="hs_pct_roll5", color="name", markers=True, color_discrete_map=colors(res),
                  hover_data={"date": True, "map": True, "hs_pct": ":.1%"},
                  labels={"match_no": "Match #", "hs_pct_roll5": "HS% (rolling 5)", "name": ""})
    fig.update_yaxes(tickformat=".0%")
    return _layout(fig, "Headshot %, rolling 5 matches")


def weapon_hs(res: Results, min_hits: int = 20):
    w = res.weapons[res.weapons.hits >= min_hits].copy()
    if w.empty:
        return _layout(go.Figure(), f"Headshot % by weapon (no weapon has {min_hits}+ hits yet)")
    w["err_lo"], w["err_hi"] = w.hs_pct - w.hs_lo, w.hs_hi - w.hs_pct
    fig = px.scatter(w, x="hs_pct", y="weapon", color="name", error_x="err_hi", error_x_minus="err_lo",
                     color_discrete_map=colors(res), hover_data={"hits": True},
                     labels={"hs_pct": "HS%", "weapon": "", "name": ""})
    fig.update_xaxes(tickformat=".0%")
    return _layout(fig, "HS% by bought weapon (damage rows don't name the weapon: approximation)", 120 + 40 * w.weapon.nunique())


def aim_scatter(res: Results):
    pop = res.population
    fig = go.Figure()
    o = pop[~pop.is_squad]
    fig.add_scatter(x=o.adr, y=o.hs_pct_shrunk, mode="markers", marker=dict(color=MUTED, size=7), name="Others",
                    text=o.name, hovertemplate="%{text}<br>ADR %{x:.1f}<br>HS% %{y:.1%}<extra></extra>")
    s = pop[pop.is_squad]
    cm = colors(res)
    fig.add_scatter(x=s.adr, y=s.hs_pct_shrunk, mode="markers+text", text=s.name, textposition="top center",
                    marker=dict(color=[cm.get(n, PALETTE[0]) for n in s.name], size=12), name="Squad",
                    hovertemplate="%{text}<br>ADR %{x:.1f}<br>HS% %{y:.1%}<extra></extra>")
    fig.update_yaxes(tickformat=".0%", title="HS% (shrunk)")
    fig.update_xaxes(title="ADR")
    return _layout(fig, f"Aim against the field (players with ≥{res.settings['min_rounds']} rounds)")


def duels(res: Results):
    sq = res.squad_players
    fig = go.Figure()
    fig.add_bar(y=sq.name, x=sq.esr, name="Opening duel win %", orientation="h", marker_color=PALETTE[0],
                customdata=np.c_[sq.fk, sq.fd], text=(sq.esr * 100).round(0).astype(str) + "%",
                hovertemplate="%{y}: %{x:.1%} (%{customdata[0]} won, %{customdata[1]} lost)<extra></extra>")
    fig.add_bar(y=sq.name, x=sq.duel_win_pct, name="Duel conversion", orientation="h", marker_color=PALETTE[1],
                text=(sq.duel_win_pct * 100).round(0).astype(str) + "%", customdata=sq.duels,
                hovertemplate="%{y}: %{x:.1%} over %{customdata} duels<extra></extra>")
    fig.add_vline(x=0.5, line_dash="dot", line_color="gray")
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    return _layout(fig, "Opening duels and duel conversion", 80 + 70 * len(sq), barmode="group")


def refrag_ecdf(res: Results):
    rf = res.refrag.assign(seconds=res.refrag.latency_ms / 1000)
    if rf.empty:
        return _layout(go.Figure(), "Refrag latency (no trades yet)")
    fig = px.ecdf(rf, x="seconds", color="name", color_discrete_map=colors(res),
                  labels={"seconds": "Seconds after the teammate died", "name": ""})
    fig.update_yaxes(tickformat=".0%", title="Share of trade kills")
    return _layout(fig, "Refrag latency (proxy; mixes reaction with positioning)")


def situations(res: Results):
    d = res.team[~res.team.metric.str.contains("death %")].iloc[::-1]
    fig = go.Figure(go.Bar(y=d.metric, x=d.value, orientation="h", marker_color=PALETTE[0],
                           text=[f"{v:.0%} · {w}/{n}" for v, w, n in zip(d.value, d.wins, d.rounds)],
                           customdata=d.note, hovertemplate="%{y}: %{x:.1%}<br>%{customdata}<extra></extra>"))
    for m, (lo, hi, src) in PRO_REF.items():
        if m in set(d.metric):
            fig.add_shape(type="rect", x0=lo - 0.004, x1=hi + 0.004, y0=list(d.metric).index(m) - 0.45,
                          y1=list(d.metric).index(m) + 0.45, fillcolor="black", opacity=0.5, line_width=0)
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    return _layout(fig, "Situational win rates (black ticks: published pro references)", 380)


def spacing(res: Results):
    s = res.spacing
    fig = go.Figure(go.Bar(x=s.band.astype(str), y=s.traded_pct, marker_color=PALETTE[0],
                           text=[f"{v:.0%}" if pd.notna(v) else "" for v in s.traded_pct], customdata=np.c_[s.traded, s.deaths],
                           hovertemplate="%{x} units: %{y:.1%} (%{customdata[0]}/%{customdata[1]})<extra></extra>"))
    fig.update_yaxes(tickformat=".0%", range=[0, 1], title="Deaths traded")
    fig.update_xaxes(title="Nearest living teammate (map units)")
    return _layout(fig, f"Spacing decides trades ({res.settings['trade_window_ms'] / 1000:.0f} s window)")


def kast_roles(res: Results):
    sq = res.squad_players
    labels = [f"{n} ({r})" for n, r in zip(sq.name, sq.role)]
    fig = go.Figure()
    for i, r in enumerate(sq.role):
        if r in ROLE_KAST:
            lo, hi = ROLE_KAST[r]
            fig.add_shape(type="rect", x0=lo, x1=hi, y0=i - 0.35, y1=i + 0.35, fillcolor=MUTED, opacity=0.5, line_width=0)
    fig.add_scatter(x=sq.kast, y=labels, mode="markers+text", marker=dict(size=13, color=PALETTE[0]),
                    text=[f"{v:.0%}" for v in sq.kast], textposition="middle right",
                    hovertemplate="%{y}: KAST %{x:.1%}<extra></extra>", showlegend=False)
    fig.update_xaxes(tickformat=".0%", range=[0.4, 1])
    return _layout(fig, "KAST vs. pro range for the role (grey bands, esports.net)", 80 + 55 * len(sq))


def assist_heatmap(res: Results):
    names = list(res.squad_players.name)
    mat = pd.DataFrame(0, index=names, columns=names)
    for _, r in res.assists.iterrows():
        if r.assistant_name in mat.index and r.killer_name in mat.columns:
            mat.loc[r.assistant_name, r.killer_name] = r.assists
    z = mat.values.astype(float)
    np.fill_diagonal(z, np.nan)
    fig = go.Figure(go.Heatmap(z=z, x=names, y=names, colorscale="Blues", text=mat.values, texttemplate="%{text}",
                               hovertemplate="%{y} → %{x}: %{z} assists<extra></extra>", showscale=False))
    fig.update_yaxes(autorange="reversed", title="Assisting player")
    fig.update_xaxes(title="Player who got the kill")
    return _layout(fig, "Who sets up whom", 380)


def round_timeline(res: Results, match_id: str | None = None):
    m = res.tables["matches"].sort_values("started_at")
    match_id = match_id or m.iloc[-1].match_id
    k = res.kills[res.kills.match_id == match_id].merge(
        res.tables["rounds"][["match_id", "round", "winning_team", "result", "plant_ms"]], on=["match_id", "round"])
    k = k.assign(t_s=k.t_ms / 1000, rnd=k["round"] + 1)
    fig = go.Figure()
    mine = k[k.killer_team.astype(str) == "Focus"]
    theirs = k[k.killer_team.astype(str) != "Focus"]
    hover = "R%{y} · %{x:.1f}s<br>%{customdata[0]} killed %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
    for df, name, sym, col in [(mine, "Squad kill", "circle", PALETTE[0]), (theirs, "Squad death", "circle-open", BAD)]:
        fig.add_scatter(x=df.t_s, y=df.rnd, mode="markers", name=name,
                        marker=dict(symbol=sym, size=np.where(df.is_first, 13, 9), color=col, line=dict(width=2, color=col)),
                        customdata=np.c_[df.killer_name, df.victim_name, df.weapon], hovertemplate=hover)
    tr = k[k.is_trade]
    fig.add_scatter(x=tr.t_s, y=tr.rnd, mode="markers", name="Trade", hoverinfo="skip",
                    marker=dict(symbol="circle-open", size=19, color="black", line=dict(width=1)))
    pl = k.drop_duplicates("rnd").dropna(subset=["plant_ms"])
    fig.add_scatter(x=pl.plant_ms / 1000, y=pl.rnd, mode="markers", name="Plant",
                    marker=dict(symbol="line-ns", size=16, line=dict(width=3, color="gray")), hoverinfo="skip")
    rw = k.drop_duplicates("rnd")
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=rw.rnd,
                     ticktext=[f"R{r} {'W' if w == 'Focus' else 'L'}" for r, w in zip(rw.rnd, rw.winning_team)])
    fig.update_xaxes(title="Seconds into the round")
    info = m.set_index("match_id").loc[match_id]
    return _layout(fig, f"{info['map']} · {info['started_at']:%Y-%m-%d} · {info.focus_rounds}–{info.opp_rounds}",
                   120 + 22 * k.rnd.nunique())


ALL = ["profile_scores", "hit_split", "hs_trend", "weapon_hs", "aim_scatter", "duels", "refrag_ecdf",
       "situations", "spacing", "kast_roles", "assist_heatmap", "round_timeline"]
