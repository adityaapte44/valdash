"""One call from raw match files to every table the dashboards draw."""
from __future__ import annotations

import glob
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import metrics as M
from .normalize import FOCUS, load_matches

ROLE_OF = {
    **dict.fromkeys(["Jett", "Raze", "Reyna", "Phoenix", "Yoru", "Neon", "Iso", "Waylay"], "Duelist"),
    **dict.fromkeys(["Sova", "Breach", "Skye", "KAY/O", "Fade", "Gekko", "Tejo"], "Initiator"),
    **dict.fromkeys(["Brimstone", "Omen", "Viper", "Astra", "Harbor", "Clove"], "Controller"),
    **dict.fromkeys(["Killjoy", "Cypher", "Sage", "Chamber", "Deadlock", "Vyse"], "Sentinel"),
}


@dataclass
class Results:
    focus: dict
    tables: dict
    kills: pd.DataFrame
    players: pd.DataFrame          # every player, with metrics, percentiles and scores
    squad: list[str]               # puuids treated as "the squad"
    team: pd.DataFrame
    spacing: pd.DataFrame
    weapons: pd.DataFrame
    trend: pd.DataFrame
    assists: pd.DataFrame
    refrag: pd.DataFrame
    validation: pd.DataFrame | None
    settings: dict = field(default_factory=dict)

    @property
    def squad_players(self) -> pd.DataFrame:
        return self.players.loc[self.squad].reset_index()

    @property
    def population(self) -> pd.DataFrame:
        thr = self.settings["min_rounds"]
        return self.players[self.players.rounds >= thr].reset_index()


def read_focus(data_dir: Path) -> dict:
    f = Path(data_dir) / "focus.json"
    if not f.exists():
        raise FileNotFoundError(f"{f} not found: run `valdash fetch` (or `valdash synth`) first, or pass --puuid.")
    return json.loads(f.read_text())


def detect_squad(t, focus_puuid: str, min_share: float = 0.3) -> list[str]:
    """The focus player plus teammates who queued with them in at least `min_share` of matches."""
    mp = t["match_players"]
    n = mp.match_id.nunique()
    mates = mp[mp.team == FOCUS].groupby("puuid").match_id.nunique()
    keep = mates[mates >= max(2, min_share * n)].index.tolist()
    return [focus_puuid] + [p for p in keep if p != focus_puuid]


def build(data_dir="data", focus_puuid: str | None = None, trade_window_ms: int = M.TRADE_WINDOW_MS,
          squad: list[str] | None = None, min_rounds: int | None = None) -> Results:
    data_dir = Path(data_dir)
    focus = read_focus(data_dir) if focus_puuid is None else {"puuid": focus_puuid}
    paths = glob.glob(str(data_dir / "raw" / "*.json"))
    t = load_matches(paths, focus_puuid=focus["puuid"])
    k = M.enrich_kills(t, trade_window_ms)
    pr = M.player_round_flags(t, k)
    pt = M.add_shrinkage_and_percentiles(M.player_table(t, k, pr), min_rounds)
    a, b = pt.attrs["prior"]
    thr = pt.attrs["min_rounds"]

    mp = t["match_players"]
    latest = mp.merge(t["matches"][["match_id", "started_at"]], on="match_id").sort_values("started_at")
    ident = latest.groupby("puuid").agg(name=("name", "last"), tag=("tag", "last"))
    main_agent = mp.groupby("puuid").agent.agg(lambda s: s.value_counts().index[0]).rename("agent")
    pt = pt.join(ident).join(main_agent)
    pt["role"] = pt.agent.map(ROLE_OF).fillna("Flex")
    squad = squad or detect_squad(t, focus["puuid"])
    squad = [p for p in squad if p in pt.index]
    pt["is_squad"] = pt.index.isin(squad)
    pt["is_focus"] = pt.index == focus["puuid"]

    # per-match trend for squad players
    pm = M.player_table(t, k, pr, by=("match_id", "puuid")).reset_index()
    pm = pm[pm.puuid.isin(squad)].merge(
        t["matches"][["match_id", "started_at", "map", "focus_rounds", "opp_rounds"]], on="match_id")
    pm = pm.merge(mp[["match_id", "puuid", "agent"]], on=["match_id", "puuid"], how="left")
    pm["won"] = pm.focus_rounds > pm.opp_rounds
    pm["score"] = pm.focus_rounds.astype(str) + "–" + pm.opp_rounds.astype(str)
    pm = pm.merge(ident, left_on="puuid", right_index=True).sort_values(["puuid", "started_at"])
    pm["match_no"] = pm.groupby("puuid").cumcount() + 1
    g = pm.groupby("puuid")
    pm["hs_pct_roll5"] = (g["headshots"].transform(lambda s: s.rolling(5, min_periods=3).sum())
                          / g["hits"].transform(lambda s: s.rolling(5, min_periods=3).sum()))
    pm["kast_roll5"] = g["kast"].transform(lambda s: s.rolling(5, min_periods=3).mean())
    pm["date"] = pm.started_at.dt.strftime("%Y-%m-%d")

    names = pt["name"]
    k = k.assign(killer_name=k.killer.map(names), victim_name=k.victim.map(names))

    wh = M.weapon_hits(t)
    wh = wh[wh.puuid.isin(squad)].assign(name=lambda d: d.puuid.map(names))

    ka = t["kill_assists"]
    ka = ka[ka.assistant.isin(squad) & ka.killer.isin(squad)]
    net = ka.groupby(["assistant", "killer"]).size().rename("assists").reset_index()
    net["assistant_name"], net["killer_name"] = net.assistant.map(names), net.killer.map(names)

    rf = k[k.is_trade & (k.killer_team.astype(str) == FOCUS) & k.killer.isin(squad)]
    rf = rf.assign(name=rf.killer.map(names))[["name", "latency_ms"]]

    validation = None
    truth_f = data_dir / "truth.json"
    if truth_f.exists():
        truth = pd.DataFrame(json.loads(truth_f.read_text())).set_index("puuid")
        validation = validate_proxies(pt[pt.rounds >= thr], truth)

    return Results(
        focus=focus, tables=t, kills=k, players=pt, squad=squad,
        team=M.team_summary(M.team_situations(t, k), k), spacing=M.spacing_vs_trade(k),
        weapons=wh, trend=pm, assists=net, refrag=rf, validation=validation,
        settings=dict(trade_window_ms=trade_window_ms, min_rounds=thr, prior=(a, b),
                      n_matches=t["matches"].match_id.nunique()),
    )


def validate_proxies(pop: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Synthetic data only: does each metric track the trait it claims to measure?"""
    j = pop.join(truth[["hs_rate", "skill", "rt_ms", "teamplay"]], how="inner")
    checks = [("HS% (shrunk)", "hs_pct_shrunk", "Head-hit rate", "hs_rate", 1),
              ("ADR", "adr", "Duel skill", "skill", 1),
              ("Opening duel win %", "esr", "Reaction time", "rt_ms", -1),
              ("Duel conversion", "duel_win_pct", "Reaction time", "rt_ms", -1),
              ("Refrag latency", "refrag_ms_median", "Reaction time", "rt_ms", 1),
              ("Isolated-death %", "isolated_death_pct", "Teamplay", "teamplay", -1),
              ("Traded-death %", "traded_death_pct", "Teamplay", "teamplay", 1),
              ("KAST", "kast", "Teamplay", "teamplay", 1)]
    rows = []
    for lbl, m, tl, tr, sign in checks:
        rho = M.spearman(j[m], j[tr])
        s = rho * sign
        rows.append(dict(metric=lbl, trait=tl, rho=rho, aligned_rho=s,
                         verdict="strong" if s >= 0.6 else "moderate" if s >= 0.3 else "weak"))
    return pd.DataFrame(rows)
