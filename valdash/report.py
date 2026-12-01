"""Static single-file HTML report: open locally or host on GitHub Pages."""
from __future__ import annotations

import html
from datetime import datetime, timezone
from pathlib import Path

from . import figures as F
from .pipeline import Results

SECTIONS = [
    ("Player profiles", "Percentiles against every player in the sample. Equal-weight composites are a design choice, not a standard.",
     ["profile_scores"]),
    ("Accuracy: where hits land", "No VALORANT API reports shots fired, so this is hit placement (share of hits to head, body and legs), not hits per shot.",
     ["hit_split", "hs_trend", "weapon_hs", "aim_scatter"]),
    ("Engagement speed (a proxy, not reaction time)", "Match data has no reaction-time field and damage events have no timestamps. "
     "Peeker's advantage (≈71–141 ms) is larger than the 20–50 ms gaps that decide duels, so these show who wins fights and how fast trades come.",
     ["duels", "refrag_ecdf"]),
    ("Team coordination", "Trades use a configurable window. Positions are only recorded at kills, plants and defuses.",
     ["situations", "spacing", "kast_roles", "assist_heatmap"]),
    ("Latest match, round by round", "Filled dots are squad kills, hollow red dots squad deaths, large rings trades, grey bars plants.",
     ["round_timeline"]),
]

CSS = """body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1180px;margin:0 auto;padding:24px;color:#1d1d1f}
h1{font-weight:600;margin-bottom:4px}h2{margin-top:40px;border-bottom:1px solid #e5e5e5;padding-bottom:6px}
.note{color:#666;font-size:14px;max-width:80ch}.banner{background:#fff7e6;border-left:4px solid #f0a020;padding:8px 12px;font-size:14px;margin:12px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(520px,1fr));gap:16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:16px 0}
.kpi{border:1px solid #e5e5e5;border-radius:8px;padding:12px}.kpi b{display:block;font-size:28px;font-weight:500}
.kpi span{color:#666;font-size:13px}table{border-collapse:collapse;font-size:14px;width:100%}
td,th{padding:6px 10px;border-bottom:1px solid #eee;text-align:right}td:first-child,th:first-child{text-align:left}
footer{color:#888;font-size:12px;margin-top:40px}"""


def _table(df, cols, fmt):
    head = "".join(f"<th>{html.escape(c)}</th>" for c in cols.values())
    body = ""
    for _, r in df.iterrows():
        body += "<tr>" + "".join(f"<td>{html.escape(fmt.get(c, str)(r[c]))}</td>" for c in cols) + "</tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render(res: Results, out="report.html", title="VALORANT squad performance") -> Path:
    pct = lambda v: "—" if v != v else f"{v:.1%}"  # noqa: E731
    parts = [f"<h1>{html.escape(title)}</h1>"]
    synthetic = res.focus.get("source") == "synthetic"
    if synthetic:
        parts.append('<div class="banner">Sample data: synthetic matches in HenrikDev v4 format with planted player traits. '
                     'Run <code>valdash fetch</code> with your own key to analyse real matches.</div>')
    team = res.team.set_index("metric")
    kp = ""
    for m in ["Round win %", "5v4 conversion", "Traded-death %", "Clutch (1vX) win %"]:
        r = team.loc[m]
        kp += f'<div class="kpi"><span>{m}</span><b>{pct(r.value)}</b><span>{r.wins} of {r.rounds}</span></div>'
    parts.append(f'<div class="kpis">{kp}</div>')
    sq = res.squad_players
    parts.append(_table(sq, {"name": "Player", "role": "Role", "rounds": "Rounds", "kd": "K/D", "adr": "ADR", "hs_pct": "HS%",
                             "kast": "KAST", "esr": "Opening win %", "traded_death_pct": "Traded deaths",
                             "isolated_death_pct": "Isolated deaths"},
                        {"kd": lambda v: f"{v:.2f}", "adr": lambda v: f"{v:.1f}", "hs_pct": pct, "kast": pct, "esr": pct,
                         "traded_death_pct": pct, "isolated_death_pct": pct, "rounds": lambda v: str(int(v))}))
    first = True
    for h, note, figs in SECTIONS:
        parts.append(f"<h2>{html.escape(h)}</h2><p class='note'>{html.escape(note)}</p><div class='grid'>")
        for name in figs:
            fig = getattr(F, name)(res)
            parts.append("<div>" + fig.to_html(full_html=False, include_plotlyjs="cdn" if first else False) + "</div>")
            first = False
        parts.append("</div>")
    if res.validation is not None:
        parts.append("<h2>Do the proxies measure what they claim?</h2><p class='note'>Spearman correlation of each metric "
                     "with the trait planted in the simulator (signed so higher = agreement). Tests the metrics against "
                     "the simulator's assumptions, not real players.</p>")
        parts.append(_table(res.validation, {"metric": "Metric", "trait": "Planted trait", "aligned_rho": "Agreement (ρ)",
                                             "verdict": "Verdict"}, {"aligned_rho": lambda v: f"{v:.2f}"}))
    s = res.settings
    parts.append(f"<footer>{s['n_matches']} matches · trade window {s['trade_window_ms']} ms · population ≥{s['min_rounds']} rounds · "
                 f"generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by valdash</footer>")
    doc = f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>" \
          f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>{''.join(parts)}</body></html>"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out
