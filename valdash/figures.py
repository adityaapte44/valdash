"""Plotly figures shared by the Streamlit app and the static HTML report (dark ``valdash_dark`` template)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import theme as T
from .pipeline import Results

TEMPLATE = T.register_plotly_template()
PALETTE = list(T.SERIES)
MUTED = T.OTHERS
BAD = T.C["loss"]
PRO_REF = {"5v4 conversion": (0.71, 0.71, "Masters Berlin 2021"), "Clutch (1vX) win %": (0.20, 0.25, "top VCT players")}
ROLE_KAST = {"Duelist": (0.55, 0.65), "Initiator": (0.58, 0.67), "Sentinel": (0.68, 0.73), "Controller": (0.69, 0.74)}
HIT_COLORS = {"Head": T.SEQUENTIAL[4], "Body": T.SEQUENTIAL[2], "Legs": T.SEQUENTIAL[1]}


def _has_legend(fig) -> bool:
    shown = [t for t in fig.data if t.showlegend is not False and t.name]
    return fig.layout.showlegend is not False and len(shown) > 1


def _layout(fig, title=None, height=360, **kw):
    legend = _has_legend(fig)
    top = (40 if title else 8) + (30 if legend else 0) + 16
    margin = dict(l=48, r=16, t=top, b=52)
    margin.update(kw.pop("margin", {}))
    fig.update_layout(
        title=dict(text=title.upper() if title else None, y=1, yref="container", yanchor="top", pad=dict(t=14)),
        height=height, template=TEMPLATE, margin=margin, **kw)
    return fig


def colors(res: Results) -> dict:
    """Series colour per squad player, fixed by roster order."""
    return T.player_colors(res.squad_players["name"])


def _player_panels(res: Results, cols, titles, fmt, height=None, ref=None):
    """One small-multiple bar panel per metric; bars coloured per player."""
    sq = res.squad_players
    cm = colors(res)
    fig = make_subplots(rows=1, cols=len(cols), shared_yaxes=True, horizontal_spacing=0.07,
                        subplot_titles=[t.upper() for t in titles])
    for i, c in enumerate(cols, start=1):
        vals = sq[c]
        fig.add_bar(y=sq.name, x=vals, orientation="h", marker_color=[cm[n] for n in sq.name], showlegend=False,
                    text=[fmt(v) for v in vals], textposition="outside", cliponaxis=False,
                    textfont=dict(color=T.C["text"]), name=titles[i - 1],
                    hovertemplate="%{y}: %{text}<extra>" + titles[i - 1] + "</extra>", row=1, col=i)
        if ref is not None:
            fig.add_vline(x=ref, line_dash="dot", line_color=T.C["border_strong"], row=1, col=i)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="")
    for ann in fig.layout.annotations:
        ann.font = dict(family=T.FONT_DISPLAY, size=12, color=T.C["text2"])
        ann.xanchor, ann.x = "left", ann.x - (1 / len(cols)) / 2 + 0.01
    return fig, height or (100 + 52 * len(sq))


def profile_scores(res: Results):
    fig, h = _player_panels(res, ["score_aim", "score_speed", "score_coord"], ["Aim", "Speed (proxy)", "Coordination"],
                            lambda v: f"{v:.0f}", ref=50)
    fig.update_xaxes(range=[0, 118], tickvals=[0, 50, 100], tickangle=0, showgrid=True)
    return _layout(fig, "Percentile scores · equal-weight composites (weights are a design choice)", h,
                   margin=dict(t=82))


def hit_split(res: Results):
    sq = res.squad_players
    fig = go.Figure()
    for col, lbl in [("hs_pct", "Head"), ("bs_pct", "Body"), ("ls_pct", "Legs")]:
        fig.add_bar(y=sq.name, x=sq[col], name=lbl, orientation="h", marker_color=HIT_COLORS[lbl],
                    marker_line=dict(color=T.C["surface"], width=1),
                    hovertemplate="%{y}: %{x:.1%} " + lbl.lower() + "<extra></extra>")
    fig.update_layout(barmode="stack", legend=dict(traceorder="normal"))
    fig.update_xaxes(tickformat=".0%", range=[0, 1], showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="")
    for _, r in sq.iterrows():
        fig.add_annotation(x=1.01, y=r["name"], xref="paper", showarrow=False, xanchor="left",
                           font=dict(color=T.C["text2"], size=11),
                           text=f"<b style='color:{T.C['text']}'>{r.hs_pct:.1%}</b> HS ({r.hs_lo:.1%}–{r.hs_hi:.1%})")
    return _layout(fig, "Hit placement · share of hits, 95% Wilson CI for HS%", 110 + 46 * len(sq),
                   margin=dict(r=150))


def hs_trend(res: Results):
    tr = res.trend.dropna(subset=["hs_pct_roll5"])
    fig = px.line(tr, x="match_no", y="hs_pct_roll5", color="name", markers=True, color_discrete_map=colors(res),
                  category_orders={"name": list(res.squad_players.name)},
                  hover_data={"date": True, "map": True, "hs_pct": ":.1%"},
                  labels={"match_no": "Match # (windows need ≥ 3 matches)", "hs_pct_roll5": "HS% (rolling 5)", "name": ""})
    fig.update_traces(marker=dict(size=5))
    fig.update_yaxes(tickformat=".0%")
    fig.update_xaxes(showgrid=False)
    return _layout(fig, "Headshot %, rolling 5 matches", hovermode="x unified")


def weapon_hs(res: Results, min_hits: int = 20):
    w = res.weapons[res.weapons.hits >= min_hits].copy()
    if w.empty:
        return _layout(go.Figure(), f"Headshot % by weapon (no weapon has {min_hits}+ hits yet)")
    w["err_lo"], w["err_hi"] = w.hs_pct - w.hs_lo, w.hs_hi - w.hs_pct
    fig = px.scatter(w, x="hs_pct", y="weapon", color="name", error_x="err_hi", error_x_minus="err_lo",
                     color_discrete_map=colors(res), hover_data={"hits": True},
                     category_orders={"name": list(res.squad_players.name)[::-1]},
                     labels={"hs_pct": "HS%", "weapon": "", "name": ""})
    fig.update_traces(marker=dict(size=9), error_x=dict(thickness=1.2, width=3))
    fig.update_layout(scattermode="group", scattergap=0.35, legend=dict(traceorder="reversed"))
    fig.update_xaxes(tickformat=".0%")
    fig.update_yaxes(showgrid=False)
    return _layout(fig, "HS% by bought weapon (approximation: damage rows don't name the weapon)",
                   150 + 40 * w.weapon.nunique())


def aim_scatter(res: Results):
    pop = res.population
    fig = go.Figure()
    o = pop[~pop.is_squad]
    fig.add_scatter(x=o.adr, y=o.hs_pct_shrunk, mode="markers", name="Others", showlegend=False,
                    marker=dict(color=T.rgba(MUTED, .45), size=7, line=dict(width=0)),
                    text=o.name, hovertemplate="%{text}<br>ADR %{x:.1f}<br>HS% %{y:.1%}<extra></extra>")
    cm = colors(res)
    for _, r in pop[pop.is_squad].iterrows():
        c = cm.get(r["name"], PALETTE[0])
        fig.add_scatter(x=[r.adr], y=[r.hs_pct_shrunk], mode="markers+text", text=[r["name"]], name=r["name"],
                        textposition="top center", textfont=dict(color=c, size=12), showlegend=False,
                        marker=dict(color=c, size=13, line=dict(color=T.C["bg0"], width=1.5)),
                        hovertemplate="%{text}<br>ADR %{x:.1f}<br>HS% %{y:.1%}<extra></extra>")
    fig.update_yaxes(tickformat=".0%", title="HS% (shrunk)")
    fig.update_xaxes(title="ADR")
    return _layout(fig, f"Aim against the field (players with ≥{res.settings['min_rounds']} rounds)", 380)


def duels(res: Results):
    fig, h = _player_panels(res, ["esr", "duel_win_pct"], ["Opening duel win %", "Duel conversion"],
                            lambda v: f"{v:.0%}", ref=0.5)
    fig.update_xaxes(tickformat=".0%", range=[0, 1.12], tickvals=[0, .5, 1], tickangle=0, showgrid=True)
    return _layout(fig, "Opening duels and duel conversion", h, margin=dict(t=82))


def refrag_ecdf(res: Results):
    rf = res.refrag.assign(seconds=res.refrag.latency_ms / 1000)
    if rf.empty:
        return _layout(go.Figure(), "Refrag latency (no trades yet)")
    fig = px.ecdf(rf, x="seconds", color="name", color_discrete_map=colors(res),
                  category_orders={"name": list(res.squad_players.name)},
                  labels={"seconds": "Seconds after the teammate died", "name": ""})
    fig.update_yaxes(tickformat=".0%", title="Share of trade kills")
    return _layout(fig, "Refrag latency (proxy; mixes reaction with positioning)")


def situations(res: Results):
    d = res.team[~res.team.metric.str.contains("death %")].iloc[::-1]
    fig = go.Figure(go.Bar(y=d.metric, x=d.value, orientation="h", marker_color=T.TEAM_BAR, name="Squad",
                           customdata=d.note, hovertemplate="%{y}: %{x:.1%}<br>%{customdata}<extra></extra>"))
    for m, (lo, hi, src) in PRO_REF.items():
        if m in set(d.metric):
            i = list(d.metric).index(m)
            fig.add_shape(type="rect", x0=lo - 0.004, x1=hi + 0.004, y0=i - 0.45, y1=i + 0.45,
                          fillcolor=T.C["text"], opacity=0.85, line_width=0)
    for m_, v, w, n in zip(d.metric, d.value, d.wins, d.rounds):
        fig.add_annotation(x=1.0, xref="paper", y=m_, xanchor="left", showarrow=False, align="left", xshift=8,
                           text=f"<b style='color:{T.C['text']}'>{v:.0%}</b> · {w}/{n}", font=dict(size=11, color=T.C["muted"]))
    fig.update_xaxes(tickformat=".0%", range=[0, 1], tickvals=[0, .25, .5, .75, 1])
    fig.update_yaxes(showgrid=False, ticks="")
    return _layout(fig, "Situational win rates (light ticks: published pro references)", 380, margin=dict(r=104))


def spacing(res: Results):
    s = res.spacing
    fig = go.Figure(go.Bar(x=s.band.astype(str), y=s.traded_pct, marker_color=T.TEAM_BAR,
                           text=[f"{v:.0%}" if pd.notna(v) else "" for v in s.traded_pct], textposition="outside",
                           cliponaxis=False, textfont=dict(color=T.C["text"]), customdata=np.c_[s.traded, s.deaths],
                           hovertemplate="%{x} units: %{y:.1%} (%{customdata[0]}/%{customdata[1]})<extra></extra>"))
    fig.update_yaxes(tickformat=".0%", range=[0, 1], title="Deaths traded")
    fig.update_xaxes(title="Nearest living teammate (map units)", showgrid=False)
    return _layout(fig, f"Spacing decides trades ({res.settings['trade_window_ms'] / 1000:.0f} s window)", 380)


def kast_roles(res: Results):
    sq = res.squad_players
    cm = colors(res)
    labels = [f"{n} ({r})" for n, r in zip(sq.name, sq.role)]
    fig = go.Figure()
    for i, r in enumerate(sq.role):
        if r in ROLE_KAST:
            lo, hi = ROLE_KAST[r]
            fig.add_shape(type="rect", x0=lo, x1=hi, y0=i - 0.32, y1=i + 0.32, fillcolor=T.C["draw"],
                          opacity=0.28, line_width=0, layer="below")
    fig.add_scatter(x=sq.kast, y=labels, mode="markers+text", showlegend=False,
                    marker=dict(size=14, color=[cm[n] for n in sq.name], line=dict(color=T.C["bg0"], width=1.5)),
                    text=[f"{v:.0%}" for v in sq.kast], textposition="middle right",
                    textfont=dict(color=T.C["text"]), hovertemplate="%{y}: KAST %{x:.1%}<extra></extra>")
    fig.update_xaxes(tickformat=".0%", range=[0.4, 1])
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", range=[len(sq) - 0.5, -0.5])
    return _layout(fig, "KAST vs. pro range for the role (grey bands, esports.net)", 110 + 52 * len(sq))


def assist_heatmap(res: Results):
    names = list(res.squad_players.name)
    mat = pd.DataFrame(0, index=names, columns=names)
    for _, r in res.assists.iterrows():
        if r.assistant_name in mat.index and r.killer_name in mat.columns:
            mat.loc[r.assistant_name, r.killer_name] = r.assists
    z = mat.values.astype(float)
    np.fill_diagonal(z, np.nan)
    text = mat.values.astype(str)
    np.fill_diagonal(text, "")
    fig = go.Figure(go.Heatmap(z=z, x=names, y=names, colorscale=T.SEQ_SCALE, text=text, texttemplate="%{text}",
                               textfont=dict(size=13), xgap=2, ygap=2,
                               hovertemplate="%{y} → %{x}: %{z} assists<extra></extra>", showscale=False))
    cm = colors(res)
    fig.update_yaxes(autorange="reversed", title="Assisting player", showgrid=False, ticks="", showline=False,
                     tickvals=names, ticktext=[f"<span style='color:{cm[n]}'>●</span> {n}" for n in names])
    fig.update_xaxes(title="Player who got the kill", showgrid=False, ticks="", showline=False)
    return _layout(fig, "Who sets up whom", 380, plot_bgcolor=T.C["bg1"])


def round_timeline(res: Results, match_id: str | None = None):
    m = res.tables["matches"].sort_values("started_at")
    match_id = match_id or m.iloc[-1].match_id
    k = res.kills[res.kills.match_id == match_id].merge(
        res.tables["rounds"][["match_id", "round", "winning_team", "result", "plant_ms"]], on=["match_id", "round"])
    k = k.assign(t_s=k.t_ms / 1000, rnd=k["round"] + 1)
    fig = go.Figure()
    rw = k.drop_duplicates("rnd")
    won = [w == "Focus" for w in rw.winning_team]
    xmax = max(float(k.t_s.max()) if len(k) else 100, 100) + 4
    # outcome strip at the left edge of every round (colour + W/L tick label)
    fig.add_bar(y=rw.rnd, x=[5] * len(rw), base=-7, orientation="h", width=0.8, showlegend=False,
                marker_color=[T.C["win"] if w else T.C["loss"] for w in won], opacity=0.9,
                customdata=["Win" if w else "Loss" for w in won], hovertemplate="Round %{y}: %{customdata}<extra></extra>")
    for r, w in zip(rw.rnd, won):
        fig.add_shape(type="rect", x0=-1.5, x1=xmax, y0=r - 0.45, y1=r + 0.45, line_width=0, layer="below",
                      fillcolor=T.C["win"] if w else T.C["loss"], opacity=0.06)
    hover = "R%{y} · %{x:.1f}s<br>%{customdata[0]} killed %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
    cm = colors(res)
    mine = k[k.killer_team.astype(str) == "Focus"]
    for name in res.squad_players.name:
        df = mine[mine.killer_name == name]
        if df.empty:
            continue
        fig.add_scatter(x=df.t_s, y=df.rnd, mode="markers", name=f"{name} kill",
                        marker=dict(symbol="circle", size=np.where(df.is_first, 13, 9), color=cm[name], opacity=1,
                                    line=dict(width=1, color=T.C["bg0"])),
                        customdata=np.c_[df.killer_name, df.victim_name, df.weapon], hovertemplate=hover)
    rest = mine[~mine.killer_name.isin(cm)]
    if len(rest):
        fig.add_scatter(x=rest.t_s, y=rest.rnd, mode="markers", name="Other kill",
                        marker=dict(size=9, color=MUTED), customdata=np.c_[rest.killer_name, rest.victim_name, rest.weapon],
                        hovertemplate=hover)
    theirs = k[k.killer_team.astype(str) != "Focus"]
    fig.add_scatter(x=theirs.t_s, y=theirs.rnd, mode="markers", name="Squad death",
                    marker=dict(symbol="circle-open", size=np.where(theirs.is_first, 13, 9), color=T.C["text2"], opacity=1,
                                line=dict(width=2, color=T.C["text2"])),
                    customdata=np.c_[theirs.killer_name, theirs.victim_name, theirs.weapon], hovertemplate=hover)
    tr = k[k.is_trade]
    fig.add_scatter(x=tr.t_s, y=tr.rnd, mode="markers", name="Trade", hoverinfo="skip",
                    marker=dict(symbol="circle-open", size=20, color=T.C["text"], line=dict(width=1, color=T.C["text"])))
    pl = rw.dropna(subset=["plant_ms"])
    fig.add_scatter(x=pl.plant_ms / 1000, y=pl.rnd, mode="markers", name="Plant",
                    marker=dict(symbol="line-ns", size=16, color=T.C["draw"], line=dict(width=3, color=T.C["draw"])),
                    hovertemplate="R%{y}: plant at %{x:.1f}s<extra></extra>")
    fig.update_yaxes(autorange="reversed", tickmode="array", tickvals=rw.rnd, showgrid=False, ticks="",
                     ticktext=[f"R{r} {'W' if w else 'L'}" for r, w in zip(rw.rnd, won)], tickfont=dict(size=10))
    fig.update_xaxes(title="Seconds into the round", range=[-7.5, xmax], zeroline=False)
    info = m.set_index("match_id").loc[match_id]
    return _layout(fig, f"{info['map']} · {info['started_at']:%Y-%m-%d} · {info.focus_rounds}–{info.opp_rounds}",
                   150 + 20 * k.rnd.nunique(), bargap=0.1, legend=dict(itemclick="toggleothers"))


ALL = ["profile_scores", "hit_split", "hs_trend", "weapon_hs", "aim_scatter", "duels", "refrag_ecdf",
       "situations", "spacing", "kast_roles", "assist_heatmap", "round_timeline"]
