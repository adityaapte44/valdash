"""Pure-pandas metric engine. No UI imports.

Families
  accuracy       hit placement (HS/BS/LS %, Wilson CI, empirical-Bayes HS%), ADR, per-weapon HS%
  speed proxies  opening-duel win rate (ESR), refrag latency, duel conversion, opening timing
  coordination   KAST, traded-death %, trade kills, isolated deaths, assists, team conversions
Definitions follow SPEC.md §3; the trade window is one constant.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADE_WINDOW_MS = 5000      # THESPIKE uses 5 s; awpy KAST uses 3 s. Configurable.
ISOLATION_RADIUS = 1500     # map units; nearest living teammate farther than this = isolated death
MIN_ROUNDS_POP = 60         # population members need at least this many rounds (auto-lowered for small samples)
FOCUS, OPP = "Focus", "Opponent"


# ---------------------------------------------------------------- helpers
def spearman(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation without SciPy."""
    d = pd.concat([a, b], axis=1).dropna()
    return d.iloc[:, 0].rank().corr(d.iloc[:, 1].rank())


def wilson(k, n, z=1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = k / n
        den = 1 + z**2 / n
        c = (p + z**2 / (2 * n)) / den
        h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return c - h, c + h


def beta_prior(k, n, min_n=100):
    """Method-of-moments beta prior from players with >= min_n trials."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    m = n >= min_n
    if m.sum() < 5:                      # small samples: fall back to everyone with some hits
        m = n >= max(10, np.nanmedian(n) / 2)
    p = k[m] / n[m]
    mu = p.mean()
    var_obs = p.var(ddof=1)
    var_binom = np.mean(mu * (1 - mu) / n[m])
    var_true = max(var_obs - var_binom, 1e-5)
    s = mu * (1 - mu) / var_true - 1
    return mu * s, (1 - mu) * s


# ---------------------------------------------------------------- event features
def trades(kills: pd.DataFrame, window_ms: int = TRADE_WINDOW_MS) -> pd.DataFrame:
    """Pairs (A, B): B kills A's killer within window, B's killer on A's victim's team."""
    k = kills[["kill_id", "match_id", "round", "t_ms", "killer", "victim", "victim_team", "killer_team"]].copy()
    k[["victim_team", "killer_team"]] = k[["victim_team", "killer_team"]].astype(str)
    c = k.merge(k, on=["match_id", "round"], suffixes=("_a", "_b"))
    c = c[(c.victim_b == c.killer_a) & (c.t_ms_b > c.t_ms_a) & (c.t_ms_b - c.t_ms_a <= window_ms)
          & (c.killer_team_b == c.victim_team_a)]
    out = c[["kill_id_a", "kill_id_b", "victim_a", "killer_b", "t_ms_a", "t_ms_b"]].copy()
    out["latency_ms"] = out.t_ms_b - out.t_ms_a
    return out.drop_duplicates("kill_id_a")


def enrich_kills(t: dict[str, pd.DataFrame], window_ms: int = TRADE_WINDOW_MS) -> pd.DataFrame:
    k = t["kills"].copy()
    tr = trades(k, window_ms)
    k["was_traded"] = k.kill_id.isin(tr.kill_id_a)
    k["is_trade"] = k.kill_id.isin(tr.kill_id_b)
    # one trade kill can avenge several deaths: keep the shortest latency
    lat = tr.groupby("kill_id_b")["latency_ms"].min().rename_axis("kill_id").reset_index()
    k = k.merge(lat, on="kill_id", how="left")
    assert k.kill_id.is_unique
    k["is_first"] = k["seq"] == 0
    # nearest living teammate of the victim at the moment of death
    kp = t["kill_positions"].merge(k[["kill_id", "victim", "victim_team", "victim_x", "victim_y"]], on="kill_id")
    mates = kp[(kp.team == kp.victim_team) & (kp.puuid != kp.victim)].copy()
    mates["d"] = np.hypot(mates.x - mates.victim_x, mates.y - mates.victim_y)
    nearest = mates.groupby("kill_id")["d"].min().rename("nearest_mate")
    k = k.merge(nearest, on="kill_id", how="left")
    k["isolated"] = k["nearest_mate"].isna() | (k["nearest_mate"] > ISOLATION_RADIUS)
    # players alive after each kill (revives can make this approximate; clipped to 0..5)
    k["_f"] = (k["victim_team"].astype(str) == FOCUS).astype(int)
    k["_o"] = 1 - k["_f"]
    k["focus_alive"] = (5 - k.groupby(["match_id", "round"])["_f"].cumsum()).clip(0, 5)
    k["opp_alive"] = (5 - k.groupby(["match_id", "round"])["_o"].cumsum()).clip(0, 5)
    return k.drop(columns=["_f", "_o"])


def player_round_flags(t, k) -> pd.DataFrame:
    pr = t["player_rounds"][["match_id", "round", "puuid", "team", "side", "weapon", "loadout_value"]].copy()
    key = ["match_id", "round", "puuid"]
    kills_n = k.groupby(["match_id", "round", "killer"]).size().rename("k").reset_index().rename(columns={"killer": "puuid"})
    # a revived player can die twice in a round: keep the last death
    died = (k.sort_values("t_ms").groupby(["match_id", "round", "victim"], as_index=False)["was_traded"].last()
            .rename(columns={"victim": "puuid"}))
    ast = t["kill_assists"].groupby(["match_id", "round", "assistant"]).size().rename("a").reset_index().rename(columns={"assistant": "puuid"})
    pr = pr.merge(kills_n, on=key, how="left").merge(ast, on=key, how="left").merge(died, on=key, how="left")
    pr[["k", "a"]] = pr[["k", "a"]].fillna(0)
    pr["died"] = pr["was_traded"].notna()
    pr["traded"] = pr["was_traded"].fillna(False).astype(bool)
    pr["kast"] = (pr.k > 0) | (pr.a > 0) | (~pr.died) | pr.traded
    rd = t["rounds"][["match_id", "round", "winning_team"]]
    pr = pr.merge(rd, on=["match_id", "round"])
    pr["won"] = pr["team"].astype(str) == pr["winning_team"]
    pr["buy"] = pd.cut(pr["loadout_value"], [-1, 1000, 3000, 99999], labels=["eco", "half", "full"])
    return pr


def duel_pairs(t, k) -> pd.DataFrame:
    """Player pairs that damaged each other in a round and where one killed the other."""
    d = t["damage_events"]
    both = d.merge(d, left_on=["match_id", "round", "attacker", "receiver"],
                   right_on=["match_id", "round", "receiver", "attacker"], suffixes=("", "_r"))
    both = both[["match_id", "round", "attacker", "receiver"]]
    kk = k[["match_id", "round", "killer", "victim"]]
    won = both.merge(kk, left_on=["match_id", "round", "attacker", "receiver"],
                     right_on=["match_id", "round", "killer", "victim"], how="left")["killer"].notna()
    lost = both.merge(kk, left_on=["match_id", "round", "attacker", "receiver"],
                      right_on=["match_id", "round", "victim", "killer"], how="left")["killer"].notna()
    both = both.assign(won=won.values, lost=lost.values)
    return both[both.won | both.lost]


# ---------------------------------------------------------------- per-player aggregates
def player_table(t, k, pr, by=("puuid",)) -> pd.DataFrame:
    by = list(by)
    d = t["damage_events"].merge(
        t["player_rounds"][["match_id", "round", "puuid"]].rename(columns={"puuid": "attacker"}),
        on=["match_id", "round", "attacker"])
    d = d.rename(columns={"attacker": "puuid"})
    g = pr.groupby(by, observed=True)
    out = pd.DataFrame({
        "rounds": g.size(),
        "kills": g["k"].sum(), "assists": g["a"].sum(), "deaths": g["died"].sum(),
        "kast": g["kast"].mean(),
        "traded_deaths": g["traded"].sum(),
        "rounds_won": g["won"].sum(),
    })
    hits = d.groupby(by, observed=True)[["headshots", "bodyshots", "legshots", "damage"]].sum()
    out = out.join(hits)
    out["hits"] = out[["headshots", "bodyshots", "legshots"]].sum(axis=1)
    out["hs_pct"] = out.headshots / out.hits
    out["bs_pct"] = out.bodyshots / out.hits
    out["ls_pct"] = out.legshots / out.hits
    out["hs_lo"], out["hs_hi"] = wilson(out.headshots, out.hits)
    out["adr"] = out.damage / out.rounds
    out["kd"] = out.kills / out.deaths.replace(0, np.nan)
    out["traded_death_pct"] = out.traded_deaths / out.deaths
    out["assists_pr"] = out.assists / out.rounds
    out["win_pct"] = out.rounds_won / out.rounds

    kk = k.rename(columns={"killer": "puuid"})
    kv = k.rename(columns={"victim": "puuid"})
    if "match_id" in by:
        pass
    out["fk"] = kk[kk.is_first].groupby(by).size()
    out["fd"] = kv[kv.is_first].groupby(by).size()
    out[["fk", "fd"]] = out[["fk", "fd"]].fillna(0)
    out["esr"] = out.fk / (out.fk + out.fd)
    out["opening_attempts"] = out.fk + out.fd
    out["trade_kills"] = kk[kk.is_trade].groupby(by).size()
    out["trade_kills"] = out["trade_kills"].fillna(0)
    out["trade_kills_pr"] = out.trade_kills / out.rounds
    out["refrag_ms_median"] = kk[kk.is_trade].groupby(by)["latency_ms"].median()
    out["isolated_death_pct"] = kv.groupby(by)["isolated"].mean()
    out["opening_time_median_s"] = pd.concat([kk[kk.is_first], kv[kv.is_first]]).groupby(by)["t_ms"].median() / 1000
    dp = duel_pairs(t, k).rename(columns={"attacker": "puuid"})
    gd = dp.groupby(by)
    out["duels"] = gd.size()
    out["duel_win_pct"] = gd["won"].mean()
    return out


def population_threshold(pt: pd.DataFrame, preferred: int = MIN_ROUNDS_POP, min_players: int = 15) -> int:
    """Use `preferred` rounds if enough players qualify, else lower it (real data rarely repeats opponents)."""
    for thr in (preferred, 40, 20, 13, 1):
        if (pt.rounds >= thr).sum() >= min_players:
            return thr
    return 1


def add_shrinkage_and_percentiles(pt: pd.DataFrame, min_rounds: int | None = None) -> pd.DataFrame:
    pt = pt.copy()
    a, b = beta_prior(pt.headshots.fillna(0), pt.hits.fillna(0))
    pt["hs_pct_shrunk"] = (pt.headshots + a) / (pt.hits + a + b)
    thr = population_threshold(pt) if min_rounds is None else min_rounds
    pop = pt[pt.rounds >= thr]
    higher = ["hs_pct_shrunk", "adr", "esr", "duel_win_pct", "kast", "traded_death_pct", "assists_pr"]
    lower = ["refrag_ms_median", "isolated_death_pct"]
    for c in higher + lower:
        ref = pop[c].dropna().to_numpy()
        vals = pt[c].to_numpy(float)
        pct = np.array([np.nan if np.isnan(v) else (np.sum(ref < v) + 0.5 * np.sum(ref == v)) / len(ref) * 100
                        for v in vals])
        pt[f"pct_{c}"] = 100 - pct if c in lower else pct
    pt["score_aim"] = pt[["pct_hs_pct_shrunk", "pct_adr"]].mean(axis=1)
    pt["score_speed"] = pt[["pct_esr", "pct_duel_win_pct", "pct_refrag_ms_median"]].mean(axis=1)
    pt["score_coord"] = pt[["pct_kast", "pct_traded_death_pct", "pct_isolated_death_pct", "pct_assists_pr"]].mean(axis=1)
    pt.attrs["prior"] = (a, b)
    pt.attrs["min_rounds"] = thr
    return pt


def weapon_hits(t) -> pd.DataFrame:
    """Hits attributed to the attacker's bought weapon that round (approximation)."""
    d = t["damage_events"].merge(
        t["player_rounds"][["match_id", "round", "puuid", "weapon"]].rename(columns={"puuid": "attacker"}),
        on=["match_id", "round", "attacker"])
    g = d.groupby(["attacker", "weapon"], observed=True)[["headshots", "bodyshots", "legshots"]].sum()
    g["hits"] = g.sum(axis=1)
    g = g[g.hits > 0]
    g["hs_pct"] = g.headshots / g.hits
    g["hs_lo"], g["hs_hi"] = wilson(g.headshots, g.hits)
    return g.reset_index().rename(columns={"attacker": "puuid"})


# ---------------------------------------------------------------- team level
def team_situations(t, k, team=FOCUS) -> pd.DataFrame:
    """One row per round with the squad's situational outcomes."""
    r = t["rounds"].copy()
    r["won"] = r.winning_team == team
    r["side"] = np.where(r.attacking_team == team, "Attack", "Defense")
    first = k[k.is_first][["match_id", "round", "killer_team"]]
    r = r.merge(first, on=["match_id", "round"], how="left")
    r["got_first_blood"] = r.killer_team.astype(str) == team
    r["planted"] = r.plant_ms.notna()
    # clutch: first moment the squad is down to exactly 1 alive with enemies alive
    mine = "focus_alive" if team == FOCUS else "opp_alive"
    theirs = "opp_alive" if team == FOCUS else "focus_alive"
    cl = k[(k[mine] == 1) & (k[theirs] >= 1)].groupby(["match_id", "round"]).first()[[theirs]]
    cl = cl.rename(columns={theirs: "clutch_vs"}).reset_index()
    r = r.merge(cl, on=["match_id", "round"], how="left")
    return r


def team_summary(sit: pd.DataFrame, k: pd.DataFrame, team=FOCUS) -> pd.DataFrame:
    rows = []

    def add(metric, num, den, note):
        rows.append(dict(metric=metric, value=(num / den) if den else np.nan, wins=int(num), rounds=int(den), note=note))

    add("Round win %", sit.won.sum(), len(sit), "All rounds")
    for s in ("Attack", "Defense"):
        x = sit[sit.side == s]
        add(f"{s} win %", x.won.sum(), len(x), f"Rounds on {s.lower()}")
    x = sit[sit.got_first_blood]
    add("5v4 conversion", x.won.sum(), len(x), "Won after the squad took first blood (pro ref ≈71%)")
    x = sit[~sit.got_first_blood & sit.killer_team.notna()]
    add("4v5 conversion", x.won.sum(), len(x), "Won after losing first blood")
    x = sit[(sit.side == "Attack") & sit.planted]
    add("Post-plant win %", x.won.sum(), len(x), "Attack rounds with a plant")
    x = sit[(sit.side == "Defense") & sit.planted]
    add("Retake win %", x.won.sum(), len(x), "Defense rounds where the enemy planted")
    x = sit[sit.clutch_vs.notna()]
    add("Clutch (1vX) win %", x.won.sum(), len(x), "Squad down to its last player (top pros ≈20–25%)")
    deaths = k[k.victim_team.astype(str) == team]
    add("Traded-death %", deaths.was_traded.sum(), len(deaths), f"Squad deaths avenged within {TRADE_WINDOW_MS/1000:.0f} s")
    add("Isolated-death %", deaths.isolated.sum(), len(deaths), f"No living teammate within {ISOLATION_RADIUS} units")
    return pd.DataFrame(rows)


def spacing_vs_trade(k: pd.DataFrame, team=FOCUS) -> pd.DataFrame:
    d = k[(k.victim_team.astype(str) == team) & k.nearest_mate.notna()].copy()
    bins = [0, 500, 1000, 1500, 2000, 3000, 99999]
    labels = ["<500", "500–1k", "1k–1.5k", "1.5k–2k", "2k–3k", "3k+"]
    d["band"] = pd.cut(d.nearest_mate, bins, labels=labels)
    g = d.groupby("band", observed=False)["was_traded"].agg(["sum", "count"]).reset_index()
    g["traded_pct"] = g["sum"] / g["count"]
    g["band_order"] = range(len(g))
    return g.rename(columns={"sum": "traded", "count": "deaths"})
