"""Write dashboard datasets as JSON {rows, meta} (used by the Claude dashboard and any JS front end)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from .pipeline import Results, build

HERE = Path(__file__).parent


def _clean(v):
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return v


def _write(out: Path, name: str, df: pd.DataFrame, meta: list[dict]) -> int:
    rows = [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]
    meta = meta + [{"label": f, "value": (HERE / f).read_text(), "type": "code", "lang": "python"}
                   for f in ("metrics.py", "pipeline.py")]
    (out / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False))
    return len(rows)


def write_all(res: Results, out_dir="out") -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    s = res.settings
    meta = [{"label": "Input", "value": f"{s['n_matches']} matches ({res.focus.get('source', 'henrikdev')})"},
            {"label": "Trade window", "value": f"{s['trade_window_ms']} ms"},
            {"label": "HS% prior", "value": "Beta({:.1f}, {:.1f})".format(*s["prior"])}]
    sq = res.squad_players.rename(columns={"index": "puuid"})
    cols = ["puuid", "name", "agent", "role", "rounds", "kills", "deaths", "assists", "kd", "adr", "hits",
            "hs_pct", "bs_pct", "ls_pct", "hs_lo", "hs_hi", "hs_pct_shrunk", "kast", "esr", "fk", "fd",
            "duel_win_pct", "duels", "refrag_ms_median", "trade_kills", "trade_kills_pr", "traded_death_pct",
            "isolated_death_pct", "assists_pr", "opening_time_median_s", "win_pct",
            "score_aim", "score_speed", "score_coord"] + [c for c in sq.columns if c.startswith("pct_")]
    pop = res.population.rename(columns={"index": "puuid"})
    last = res.tables["matches"].sort_values("started_at").iloc[-1]
    tl = res.kills[res.kills.match_id == last.match_id].merge(
        res.tables["rounds"][["match_id", "round", "winning_team", "result", "plant_ms"]], on=["match_id", "round"])
    tl = tl.assign(round_no=tl["round"] + 1, t_s=tl.t_ms / 1000, squad_kill=tl.killer_team.astype(str) == "Focus",
                   squad_won_round=tl.winning_team == "Focus")
    counts = {
        "squad": _write(out, "squad", sq[cols], meta),
        "population": _write(out, "population", pop[["puuid", "name", "role", "is_squad", "rounds", "hs_pct",
                                                    "hs_pct_shrunk", "adr", "kast", "esr", "duel_win_pct",
                                                    "traded_death_pct", "isolated_death_pct"]], meta),
        "trend": _write(out, "trend", res.trend[["puuid", "name", "match_id", "match_no", "date", "map", "hs_pct",
                                                 "hs_pct_roll5", "adr", "kast", "kast_roll5", "traded_death_pct",
                                                 "win_pct"]], meta),
        "team": _write(out, "team", res.team, meta),
        "spacing": _write(out, "spacing", res.spacing, meta),
        "weapons": _write(out, "weapons", res.weapons[res.weapons.hits >= 20][
            ["name", "weapon", "hits", "headshots", "hs_pct", "hs_lo", "hs_hi"]], meta),
        "timeline": _write(out, "timeline", tl[["round_no", "t_s", "killer_name", "victim_name", "squad_kill",
                                                "is_first", "was_traded", "is_trade", "latency_ms", "weapon",
                                                "squad_won_round", "result", "plant_ms"]], meta),
        "assists": _write(out, "assists", res.assists[["assistant_name", "killer_name", "assists"]], meta),
        "refrag": _write(out, "refrag", res.refrag, meta),
    }
    if res.validation is not None:
        counts["validation"] = _write(out, "validation", res.validation, meta)
    return counts


def run(data_dir="data", out_dir="out", **kw) -> dict:
    return write_all(build(data_dir, **kw), out_dir)


if __name__ == "__main__":
    print(run())
