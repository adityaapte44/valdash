"""HenrikDev v4 match JSON (real or synthetic) -> tidy pandas tables.

Tables (one row per ...):
  matches        match
  match_players  player x match
  rounds         round
  player_rounds  player x round (economy, weapon, side)
  kills          kill event (sorted by time within round)
  kill_assists   kill x assistant
  kill_positions kill x player snapshot
  damage_events  attacker x receiver x round (the source has no timestamps)

Team ids are relabelled per match to "Focus" (the tracked player's team) and
"Opponent", so a player who switches between Red and Blue is handled uniformly.
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import pandas as pd

FOCUS, OPP = "Focus", "Opponent"


def _g(d, *path, default=None):
    """Safe nested get: _g(obj, 'a', 'b') -> obj['a']['b'] or default."""
    for p in path:
        if not isinstance(d, dict):
            return default
        d = d.get(p)
    return default if d is None else d


def infer_attackers(rounds: list[dict], teams=("Red", "Blue")) -> list[str]:
    """Attacking team per round.

    Uses `attacking_team` when present (synthetic data). Otherwise votes from
    plants (only attackers plant) on which team attacked in the first half, then
    applies the side swap at round 13 and the per-round alternation in overtime.
    Rounds with a plant always take the planter's team directly.
    """
    if rounds and all("attacking_team" in r for r in rounds):
        return [r["attacking_team"] for r in rounds]
    a, b = teams
    votes = {a: 0, b: 0}
    for r in rounds:
        t = _g(r, "plant", "player", "team")
        if t in votes:
            first_half = r["id"] < 12
            # a plant in the 2nd half by X means X defended in the 1st half
            votes[t if first_half else (b if t == a else a)] += 1 if r["id"] < 24 else 0
    first = a if votes[a] >= votes[b] else b   # ties default to Red attacking first [assumption]
    other = b if first == a else a
    out = []
    for r in rounds:
        i = r["id"]
        if i < 12:
            atk = first
        elif i < 24:
            atk = other
        else:  # overtime alternates every round [assumption: starts like round 1]
            atk = first if (i - 24) % 2 == 0 else other
        planter = _g(r, "plant", "player", "team")
        out.append(planter if planter in (a, b) else atk)
    return out


def _focus_team(d: dict, focus_puuid: str | None):
    if focus_puuid is None:
        return "Blue"
    for p in d["players"]:
        if p["puuid"] == focus_puuid:
            return p["team_id"]
    return None


def load_matches(paths, focus_puuid: str | None = None, strict: bool = False) -> dict[str, pd.DataFrame]:
    M, MP, R, PR, K, KA, KP, D = ([] for _ in range(8))
    skipped = 0
    for path in sorted(paths):
        raw = json.loads(Path(path).read_text())
        d = raw.get("data", raw)
        if not d.get("rounds") or not d.get("players"):
            skipped += 1
            continue
        ft = _focus_team(d, focus_puuid)
        if ft is None:
            skipped += 1
            continue
        lab = lambda t: FOCUS if t == ft else OPP  # noqa: E731
        meta = d["metadata"]
        mid = meta["match_id"]
        tw = {t["team_id"]: t for t in d.get("teams", [])}
        rounds = sorted(d["rounds"], key=lambda r: r["id"])
        atk = infer_attackers(rounds)
        M.append(dict(match_id=mid, map=_g(meta, "map", "name", default="Unknown"),
                      started_at=meta.get("started_at"), queue=_g(meta, "queue", "name", default=""),
                      game_version=meta.get("game_version", ""), rounds_played=len(rounds),
                      focus_rounds=_g(tw, ft, "rounds", "won", default=sum(r["winning_team"] == ft for r in rounds)),
                      opp_rounds=sum(r["winning_team"] != ft for r in rounds)))
        for p in d["players"]:
            s = p.get("stats", {})
            MP.append(dict(match_id=mid, puuid=p["puuid"], name=p.get("name", ""), tag=p.get("tag", ""),
                           team=lab(p["team_id"]), party_id=p.get("party_id"),
                           agent=_g(p, "agent", "name", default="Unknown"),
                           kills=s.get("kills", 0), deaths=s.get("deaths", 0), assists=s.get("assists", 0),
                           score=s.get("score", 0), headshots=s.get("headshots", 0),
                           bodyshots=s.get("bodyshots", 0), legshots=s.get("legshots", 0),
                           dmg_dealt=_g(s, "damage", "dealt", default=0),
                           dmg_received=_g(s, "damage", "received", default=0)))
        for r, a in zip(rounds, atk):
            R.append(dict(match_id=mid, round=r["id"], winning_team=lab(r["winning_team"]),
                          result=r.get("result", ""), attacking_team=lab(a),
                          plant_ms=_g(r, "plant", "round_time_in_ms"), plant_site=_g(r, "plant", "site"),
                          defuse_ms=_g(r, "defuse", "round_time_in_ms")))
            for st in r.get("stats", []):
                pid, team = st["player"]["puuid"], lab(st["player"]["team"])
                casts = st.get("ability_casts") or {}
                PR.append(dict(match_id=mid, round=r["id"], puuid=pid, team=team,
                               side="Attack" if team == lab(a) else "Defense",
                               weapon=_g(st, "economy", "weapon", "name", default="Unknown"),
                               armor=_g(st, "economy", "armor", "name", default="None"),
                               loadout_value=_g(st, "economy", "loadout_value", default=0),
                               score=_g(st, "stats", "score", default=0),
                               ability_casts=sum(v for v in casts.values() if isinstance(v, (int, float)))))
                for e in st.get("damage_events", []):
                    D.append(dict(match_id=mid, round=r["id"], attacker=pid,
                                  receiver=_g(e, "player", "puuid") or e.get("receiver_puuid"),
                                  headshots=e.get("headshots", 0), bodyshots=e.get("bodyshots", 0),
                                  legshots=e.get("legshots", 0), damage=e.get("damage", 0)))
        for i, k in enumerate(d.get("kills", [])):
            kid = f"{mid}-{i:04d}"
            K.append(dict(kill_id=kid, match_id=mid, round=k["round"], t_ms=k["time_in_round_in_ms"],
                          t_match_ms=k.get("time_in_match_in_ms"),
                          killer=k["killer"]["puuid"], killer_team=lab(k["killer"]["team"]),
                          victim=k["victim"]["puuid"], victim_team=lab(k["victim"]["team"]),
                          weapon=_g(k, "weapon", "name", default="Ability/Other"),
                          victim_x=_g(k, "location", "x"), victim_y=_g(k, "location", "y"),
                          n_assists=len(k.get("assistants") or [])))
            for a_ in k.get("assistants") or []:
                KA.append(dict(kill_id=kid, match_id=mid, round=k["round"], assistant=a_["puuid"],
                               killer=k["killer"]["puuid"]))
            for s in k.get("player_locations") or []:
                KP.append(dict(kill_id=kid, puuid=s["player"]["puuid"], team=lab(s["player"]["team"]),
                               x=_g(s, "location", "x"), y=_g(s, "location", "y"), view=s.get("view_radians")))
    if not M:
        raise ValueError("No usable matches found (check the data folder and the focus player).")
    if skipped:
        warnings.warn(f"Skipped {skipped} match files (incomplete, or the focus player was not in them).")

    t = dict(matches=pd.DataFrame(M), match_players=pd.DataFrame(MP), rounds=pd.DataFrame(R),
             player_rounds=pd.DataFrame(PR), kills=pd.DataFrame(K), kill_assists=pd.DataFrame(KA),
             kill_positions=pd.DataFrame(KP), damage_events=pd.DataFrame(D))
    for name, cols in dict(kill_assists=["kill_id", "match_id", "round", "assistant", "killer"],
                           kill_positions=["kill_id", "puuid", "team", "x", "y", "view"],
                           damage_events=["match_id", "round", "attacker", "receiver", "headshots",
                                          "bodyshots", "legshots", "damage"]).items():
        if t[name].empty:
            t[name] = pd.DataFrame(columns=cols)
    t["matches"]["started_at"] = pd.to_datetime(t["matches"]["started_at"], utc=True, errors="coerce")
    for c in ["headshots", "bodyshots", "legshots", "damage"]:
        t["damage_events"][c] = pd.to_numeric(t["damage_events"][c]).fillna(0).astype(int)
    for c in ["x", "y", "view"]:
        t["kill_positions"][c] = pd.to_numeric(t["kill_positions"][c], errors="coerce")
    t["kills"] = t["kills"].sort_values(["match_id", "round", "t_ms"], kind="stable").reset_index(drop=True)
    t["kills"]["seq"] = t["kills"].groupby(["match_id", "round"]).cumcount()
    problems = validate(t)
    if problems:
        msg = "; ".join(problems)
        if strict:
            raise AssertionError(msg)
        warnings.warn("Data checks: " + msg)
    return t


def validate(t: dict[str, pd.DataFrame]) -> list[str]:
    """Consistency checks. Returns a list of problems (empty = clean).

    Revives (Sage, Clove) legitimately let a player die twice or kill after a
    death, so those are reported rather than treated as corrupt data.
    """
    out = []
    k, mp = t["kills"], t["match_players"]
    if (k.groupby(["match_id", "round"]).size() > 10).any():
        out.append("a round has more than 10 deaths (revives?)")
    dead = k[["match_id", "round", "victim", "t_ms"]].rename(columns={"victim": "killer", "t_ms": "t_dead"})
    later = k.merge(dead, on=["match_id", "round", "killer"])
    n_later = int((later["t_ms"] > later["t_dead"]).sum())
    if n_later:
        out.append(f"{n_later} kills by a player after their own death (revives?)")
    ek = k.rename(columns={"killer": "puuid"}).groupby(["match_id", "puuid"]).size().rename("ek")
    chk = mp.set_index(["match_id", "puuid"])["kills"].to_frame().join(ek, how="left").fillna(0)
    n_bad = int((chk["kills"] != chk["ek"]).sum())
    if n_bad:
        out.append(f"{n_bad} player-match kill totals differ from the kill events")
    return out
