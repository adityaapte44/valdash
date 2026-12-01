"""Synthetic VALORANT matches in (approximately) HenrikDev v4 shape.

Every player has planted latent traits (hs_rate, skill, rt_ms, teamplay) so the
metrics pipeline can be validated: a metric that claims to measure a trait should
recover it. Parameters are educated guesses, not fitted to real data.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from .weapons import WEAPONS

ROLES = {
    "Duelist": ["Jett", "Raze", "Reyna", "Neon", "Phoenix"],
    "Initiator": ["Sova", "Fade", "Skye", "Breach", "Gekko"],
    "Controller": ["Omen", "Brimstone", "Viper", "Astra", "Clove"],
    "Sentinel": ["Killjoy", "Cypher", "Sage", "Chamber", "Deadlock"],
}
MAPS = ["Ascent", "Bind", "Haven", "Lotus", "Sunset", "Split", "Icebox"]
# Abstract map frame (game-unit-like). Sites and spawns per side.
SITES = {"A": (2500.0, 7500.0), "B": (7500.0, 7500.0)}
ATK_SPAWN, DEF_SPAWN = (5000.0, 1000.0), (5000.0, 9500.0)

SQUAD = [
    ("Aryan", "Duelist", "Jett"), ("Kestrel", "Initiator", "Sova"),
    ("Moss", "Controller", "Omen"), ("Vanta", "Sentinel", "Killjoy"),
    ("Lumen", "Initiator", "Fade"),
]


@dataclass
class Player:
    puuid: str
    name: str
    tag: str
    role: str
    agent: str
    hs_rate: float      # latent head-hit probability on a rifle
    leg_rate: float
    skill: float        # general duel strength, N(0,1)
    rt_ms: float        # latent simple reaction time
    teamplay: float     # 0..1: spacing discipline + willingness to trade
    rifle: str          # Vandal or Phantom
    awper: bool


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def make_player(rng, puuid, name, role=None, agent=None) -> Player:
    role = role or rng.choice(list(ROLES))
    agent = agent or rng.choice(ROLES[role])
    skill = float(rng.normal())
    hs = float(np.clip(rng.beta(6, 20) + 0.03 * skill, 0.06, 0.40))
    return Player(
        puuid=puuid, name=name, tag=f"{rng.integers(1000, 9999)}", role=role, agent=agent,
        hs_rate=hs, leg_rate=float(np.clip(rng.normal(0.10, 0.025), 0.03, 0.2)),
        skill=skill, rt_ms=float(np.clip(rng.normal(235, 22), 175, 300)),
        teamplay=float(rng.uniform(0.2, 0.95)),
        rifle=str(rng.choice(["Vandal", "Phantom"])),
        awper=bool(role in ("Sentinel", "Duelist") and rng.random() < 0.3),
    )


def _buy(credits: float, rnd: int, half_start: bool):
    if half_start:
        return "pistol"
    if credits >= 3900:
        return "full"
    if credits >= 2000:
        return "half"
    return "eco"


def _weapon(rng, p: Player, buy: str, credits: float) -> tuple[str, str, int, int]:
    """Return (weapon, armor, loadout_value, spent)."""
    if buy == "pistol":
        w = rng.choice(["Classic", "Ghost", "Sheriff"], p=[0.5, 0.3, 0.2])
        return str(w), "Light Shields" if w == "Classic" else "None", 800, int(min(credits, 800))
    if buy == "full":
        w = "Operator" if p.awper and credits >= 5700 and rng.random() < 0.6 else p.rifle
        cost = WEAPONS[w]["cost"] + 1000
        return w, "Heavy Shields", cost, cost
    if buy == "half":
        w = str(rng.choice(["Spectre", "Bulldog", "Marshal"], p=[0.6, 0.25, 0.15]))
        cost = WEAPONS[w]["cost"] + 400
        return w, "Light Shields", cost, cost
    w = str(rng.choice(["Classic", "Sheriff", "Ghost"], p=[0.5, 0.3, 0.2]))
    cost = WEAPONS[w]["cost"]
    return w, "None", cost, cost


HP = {"Heavy Shields": 150, "Light Shields": 125, "None": 100}


def _hits_to_kill(rng, shooter: Player, weapon: str, hp: int):
    """Sample hit locations until target HP is depleted. Returns (h, b, l, dmg)."""
    wt = WEAPONS[weapon]
    hs = min(0.6, shooter.hs_rate * wt["hs_factor"])
    ls = shooter.leg_rate
    h = b = l = 0
    dmg = 0.0
    while dmg < hp:
        u = rng.random()
        if u < hs:
            h += 1; dmg += wt["head"]
        elif u < hs + ls:
            l += 1; dmg += wt["leg"]
        else:
            b += 1; dmg += wt["body"]
    return h, b, l, int(min(dmg, hp))


def _chip(rng, shooter: Player, weapon: str, n_hits: int, cap: int):
    wt = WEAPONS[weapon]
    hs = min(0.6, shooter.hs_rate * wt["hs_factor"])
    h = b = l = 0
    dmg = 0.0
    for _ in range(n_hits):
        u = rng.random()
        if u < hs:
            h += 1; dmg += wt["head"]
        elif u < hs + shooter.leg_rate:
            l += 1; dmg += wt["leg"]
        else:
            b += 1; dmg += wt["body"]
    return h, b, l, int(min(dmg, cap))


def simulate_match(rng, match_id: str, team_a: list[Player], team_b: list[Player],
                   started_at: datetime, trade_cap_ms: int = 4800) -> dict:
    teams = {"Blue": team_a, "Red": team_b}
    by_id = {p.puuid: p for p in team_a + team_b}
    team_of = {p.puuid: t for t, ps in teams.items() for p in ps}
    credits = {p.puuid: 800.0 for p in by_id.values()}
    loss_streak = {"Blue": 0, "Red": 0}
    score = {"Blue": 0, "Red": 0}
    tot = {pid: dict(score=0, kills=0, deaths=0, assists=0, headshots=0, bodyshots=0,
                     legshots=0, dealt=0, received=0) for pid in by_id}
    casts_tot = {pid: dict(grenade=0, ability1=0, ability2=0, ultimate=0) for pid in by_id}
    rounds_out, kills_out = [], []
    match_clock = 0
    rnd = 0

    def pref(pid):
        p = by_id[pid]
        return {"puuid": pid, "name": p.name, "tag": p.tag, "team": team_of[pid]}

    while True:
        # end condition: first to 13, win by 2 in overtime
        if max(score.values()) >= 13 and abs(score["Blue"] - score["Red"]) >= 2:
            break
        if rnd >= 40:
            break
        half_start = rnd in (0, 12)
        if half_start:
            for pid in credits:
                credits[pid] = 800.0
            loss_streak = {"Blue": 0, "Red": 0}
        # side assignment
        if rnd < 12:
            atk = "Red"
        elif rnd < 24:
            atk = "Blue"
        else:
            atk = "Red" if rnd % 2 == 0 else "Blue"
        dfn = "Blue" if atk == "Red" else "Red"
        if rnd >= 24:
            for pid in credits:
                credits[pid] = 5000.0  # overtime: fixed credits
        # economy / loadouts
        team_buy = {}
        for t, ps in teams.items():
            avg = np.mean([credits[p.puuid] for p in ps])
            team_buy[t] = _buy(avg, rnd, half_start)
        load = {}
        for t, ps in teams.items():
            for p in ps:
                w, armor, lv, spent = _weapon(rng, p, team_buy[t], credits[p.puuid])
                spent = int(min(spent, credits[p.puuid]))
                credits[p.puuid] -= spent
                load[p.puuid] = dict(weapon=w, armor=armor, loadout_value=lv, spent=spent,
                                     remaining=int(credits[p.puuid]))
        # positions: attackers commit to a site; defenders split
        site = str(rng.choice(["A", "B"]))
        anchor = {}
        for t, ps in teams.items():
            for p in ps:
                if t == atk:
                    cx, cy = SITES[site]
                    cy -= 1800
                else:
                    s = site if rng.random() < 0.55 else ("B" if site == "A" else "A")
                    cx, cy = SITES[s]
                spread = 250 + 1600 * (1 - p.teamplay)
                anchor[p.puuid] = (cx + rng.normal(0, spread), cy + rng.normal(0, spread))

        alive = {t: [p.puuid for p in ps] for t, ps in teams.items()}
        dmg_events = {}  # (attacker, receiver) -> [h,b,l,dmg]
        rkills = []
        r_casts = {pid: dict(grenade=int(rng.integers(0, 2)), ability1=int(rng.integers(0, 3)),
                             ability2=int(rng.integers(0, 2)), ultimate=int(rng.random() < 0.12))
                   for pid in by_id}

        def add_dmg(a, r, h, b, l, d):
            cur = dmg_events.setdefault((a, r), [0, 0, 0, 0])
            cur[0] += h; cur[1] += b; cur[2] += l; cur[3] += d

        def pos(pid, t_ms):
            ax, ay = anchor[pid]
            j = 120
            return (ax + rng.normal(0, j), ay + rng.normal(0, j))

        t = int(5000 + rng.gamma(4.0, 5000))
        plant = None
        limit = 100_000
        plant_time = int(rng.uniform(35_000, 75_000))
        forced = None  # (trader, target)
        winner = result = None

        def weapon_tier(pid):
            return WEAPONS[load[pid]["weapon"]]["tier"]

        def record_kill(k, v, t_ms):
            kt, vt = team_of[k], team_of[v]
            # assists: alive teammates who chipped the victim
            assistants = []
            for mate in alive[kt]:
                if mate != k and rng.random() < 0.07 + 0.22 * by_id[mate].teamplay * (by_id[mate].role == "Initiator"):
                    h, b, l, d = _chip(rng, by_id[mate], load[mate]["weapon"], int(rng.integers(1, 3)), 90)
                    add_dmg(mate, v, h, b, l, d)
                    assistants.append(mate)
                    if len(assistants) >= 2:
                        break
            hp = HP[load[v]["armor"]] - sum(dmg_events.get((a, v), [0, 0, 0, 0])[3] for a in by_id if a != k)
            h, b, l, d = _hits_to_kill(rng, by_id[k], load[k]["weapon"], max(int(hp), 1))
            add_dmg(k, v, h, b, l, d)
            # victim sometimes damaged killer before dying
            n_back = rng.poisson(max(0.2, 1.0 + 0.4 * by_id[v].skill))
            if n_back:
                h2, b2, l2, d2 = _chip(rng, by_id[v], load[v]["weapon"], int(n_back), 140)
                add_dmg(v, k, h2, b2, l2, d2)
            alive[vt].remove(v)
            snaps = []
            for pid in alive["Blue"] + alive["Red"] + [v]:
                x, y = pos(pid, t_ms)
                snaps.append({"player": pref(pid), "view_radians": float(rng.uniform(0, 2 * math.pi)),
                              "location": {"x": int(x), "y": int(y)}})
            vx, vy = [s["location"] for s in snaps if s["player"]["puuid"] == v][0].values()
            rkills.append({
                "time_in_round_in_ms": int(t_ms),
                "time_in_match_in_ms": int(match_clock + 30_000 + t_ms),
                "round": rnd, "killer": pref(k), "victim": pref(v),
                "assistants": [pref(a) for a in assistants],
                "location": {"x": vx, "y": vy},
                "weapon": {"name": load[k]["weapon"], "type": WEAPONS[load[k]["weapon"]]["type"]},
                "secondary_fire_mode": False,
                "player_locations": snaps,
            })
            credits[k] += 200

        while alive[atk] and alive[dfn] and t < limit:
            if plant is None and t >= plant_time and len(alive[atk]) >= len(alive[dfn]) - 1:
                planter = str(rng.choice(alive[atk]))
                plant = {"round_time_in_ms": int(plant_time), "site": site,
                         "location": {"x": int(SITES[site][0]), "y": int(SITES[site][1])},
                         "player": pref(planter)}
                limit = plant_time + 45_000
            if forced:
                k, v = forced
                forced = None
                if k not in alive[team_of[k]] or v not in alive[team_of[v]]:
                    continue
                record_kill(k, v, t)
                killer, victim = k, v
            else:
                a_pool, d_pool = alive[atk], alive[dfn]
                if not rkills:  # opening duel: duelists more likely to take it
                    wa = np.array([2.5 if by_id[p].role == "Duelist" else 1.0 for p in a_pool])
                    p1 = str(rng.choice(a_pool, p=wa / wa.sum()))
                else:
                    p1 = str(rng.choice(a_pool))
                p2 = str(rng.choice(d_pool))
                P1, P2 = by_id[p1], by_id[p2]
                x = (0.9 * (P1.skill - P2.skill) + (P2.rt_ms - P1.rt_ms) / 30.0
                     + 0.6 * (weapon_tier(p1) - weapon_tier(p2))
                     + 0.25 * (len(a_pool) - len(d_pool)) - 0.15)  # small defender edge
                if rng.random() < _sig(x):
                    killer, victim = p1, p2
                else:
                    killer, victim = p2, p1
                record_kill(killer, victim, t)
            vt = team_of[victim]
            # trade opportunity: nearest alive teammate of the victim
            if alive[vt] and killer in alive[team_of[killer]]:
                vx, vy = anchor[victim]
                d = {m: math.dist(anchor[m], (vx, vy)) for m in alive[vt]}
                mate = min(d, key=d.get)
                tp = np.mean([by_id[m].teamplay for m in alive[vt]])
                p_trade = _sig(-1.3 + 3.0 * tp - d[mate] / 1200.0 + 0.6 * by_id[mate].skill)
                if rng.random() < p_trade:
                    gap = int(by_id[mate].rt_ms * 2.2 + rng.exponential(900))
                    if gap <= trade_cap_ms:
                        forced = (mate, killer)
                        t += gap
                        continue
            t += int(800 + rng.exponential(7000))

        # resolve round
        if not alive[dfn]:
            winner, result = atk, "Elimination"
        elif not alive[atk]:
            if plant:
                winner, result = dfn, "Bomb defused"
            else:
                winner, result = dfn, "Elimination"
        elif plant:
            winner, result = atk, "Bomb detonated"
        else:
            winner, result = dfn, "Round timer expired"
        defuse = None
        if result == "Bomb defused":
            dp = str(rng.choice(alive[dfn]))
            defuse = {"round_time_in_ms": int(t + 7000), "location": plant["location"], "player": pref(dp)}
        loser = "Blue" if winner == "Red" else "Red"
        score[winner] += 1
        # economy update
        for pid in teams[winner]:
            credits[pid.puuid] = min(9000, credits[pid.puuid] + 3000)
        bonus = [1900, 2400, 2900][min(loss_streak[loser], 2)]
        for pid in teams[loser]:
            credits[pid.puuid] = min(9000, credits[pid.puuid] + bonus + (300 if plant and loser == atk else 0))
        loss_streak[loser] += 1
        loss_streak[winner] = 0

        # per-player round stats
        stats = []
        for pid in by_id:
            de = [{"player": pref(r), "headshots": v[0], "bodyshots": v[1], "legshots": v[2], "damage": v[3]}
                  for (a, r), v in dmg_events.items() if a == pid]
            h = sum(e["headshots"] for e in de); b = sum(e["bodyshots"] for e in de); l = sum(e["legshots"] for e in de)
            dealt = sum(e["damage"] for e in de)
            nk = sum(1 for k in rkills if k["killer"]["puuid"] == pid)
            rs = dealt + 150 * nk
            stats.append({
                "player": pref(pid), "ability_casts": r_casts[pid], "damage_events": de,
                "stats": {"score": rs, "kills": nk, "headshots": h, "bodyshots": b, "legshots": l},
                "economy": {"loadout_value": load[pid]["loadout_value"],
                            "weapon": {"name": load[pid]["weapon"], "type": WEAPONS[load[pid]["weapon"]]["type"]},
                            "armor": {"name": load[pid]["armor"]},
                            "remaining": load[pid]["remaining"], "spent": load[pid]["spent"]},
                "was_afk": False,
            })
            T = tot[pid]
            T["score"] += rs; T["kills"] += nk; T["headshots"] += h; T["bodyshots"] += b; T["legshots"] += l
            T["dealt"] += dealt
            T["received"] += sum(v[3] for (a, r), v in dmg_events.items() if r == pid)
            T["deaths"] += sum(1 for k in rkills if k["victim"]["puuid"] == pid)
            T["assists"] += sum(1 for k in rkills for a in k["assistants"] if a["puuid"] == pid)
            for c in casts_tot[pid]:
                casts_tot[pid][c] += r_casts[pid][c]

        rounds_out.append({
            "id": rnd, "result": result, "ceremony": "CeremonyDefault",
            "winning_team": winner, "attacking_team": atk,  # attacking_team: synthetic convenience field
            "plant": plant, "defuse": defuse, "stats": stats,
        })
        kills_out.extend(rkills)
        match_clock += 30_000 + int(min(t, limit)) + 7_000
        rnd += 1

    players_out = []
    for pid, p in by_id.items():
        T = tot[pid]
        players_out.append({
            "puuid": pid, "name": p.name, "tag": p.tag, "team_id": team_of[pid],
            "party_id": "squad" if team_of[pid] == "Blue" else f"solo-{pid}",
            "agent": {"name": p.agent}, "tier": {"name": "Diamond 2"},
            "stats": {"score": T["score"], "kills": T["kills"], "deaths": T["deaths"], "assists": T["assists"],
                      "headshots": T["headshots"], "bodyshots": T["bodyshots"], "legshots": T["legshots"],
                      "damage": {"dealt": T["dealt"], "received": T["received"]}},
            "ability_casts": casts_tot[pid],
            "behavior": {"afk_rounds": 0, "rounds_in_spawn": 0, "friendly_fire": {"incoming": 0, "outgoing": 0}},
        })
    return {"status": 200, "data": {
        "metadata": {"match_id": match_id, "map": {"name": str(rng.choice(MAPS))},
                     "game_version": "synthetic-13.10", "game_length_in_ms": match_clock,
                     "started_at": started_at.isoformat(), "queue": {"name": "Competitive"},
                     "region": "na", "platform": "pc"},
        "players": players_out,
        "teams": [{"team_id": t, "won": score[t] > score["Blue" if t == "Red" else "Red"],
                   "rounds": {"won": score[t], "lost": score["Blue" if t == "Red" else "Red"]}} for t in teams],
        "rounds": rounds_out,
        "kills": kills_out,
    }}


def generate(out_dir: Path, n_matches: int = 40, pool_size: int = 45, seed: int = 7) -> None:
    rng = np.random.default_rng(seed)
    out_dir = Path(out_dir)
    (out_dir / "raw").mkdir(parents=True, exist_ok=True)
    squad = [make_player(rng, f"sq-{i}", n, r, a) for i, (n, r, a) in enumerate(SQUAD)]
    # give the squad distinct, recognisable profiles
    squad[0].hs_rate, squad[0].rt_ms, squad[0].teamplay = 0.27, 205, 0.35   # sharp, fast, lone-wolf duelist
    squad[1].teamplay = 0.85
    squad[2].hs_rate, squad[2].teamplay = 0.16, 0.90                         # weak aim, great spacing
    squad[3].rt_ms = 262
    pool = [make_player(rng, f"op-{i}", f"Opp{i:02d}") for i in range(pool_size)]
    t0 = datetime(2026, 9, 1, 19, 0, tzinfo=timezone.utc)
    for m in range(n_matches):
        idx = rng.choice(pool_size, 5, replace=False)
        opp = [pool[i] for i in idx]
        when = t0 + timedelta(days=int(m * 2.2), hours=int(rng.integers(0, 5)))
        match = simulate_match(rng, f"m{m:03d}", squad, opp, when)
        (out_dir / "raw" / f"m{m:03d}.json").write_text(json.dumps(match))
    truth = [asdict(p) | {"is_squad": p.puuid.startswith("sq-")} for p in squad + pool]
    (out_dir / "truth.json").write_text(json.dumps(truth, indent=1))
    (out_dir / "focus.json").write_text(json.dumps({"puuid": squad[0].puuid, "name": squad[0].name,
                                                    "tag": squad[0].tag, "source": "synthetic"}))
