"""Behaviour that matters for real HenrikDev data: side inference, revives, missing fields, fetching."""
import copy
import json

import pytest

from valdash import metrics as M
from valdash.fetch import fetch
from valdash.normalize import infer_attackers, load_matches
from valdash.pipeline import build
from valdash.synth import generate


@pytest.fixture(scope="module")
def synth_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("synth")
    generate(d, n_matches=6, seed=3)
    return d


def _strip_synthetic_fields(match):
    m = copy.deepcopy(match)
    for r in m["data"]["rounds"]:
        r.pop("attacking_team", None)
    return m


def test_side_inference_matches_truth(synth_dir):
    agree = total = 0
    for f in (synth_dir / "raw").glob("*.json"):
        m = json.loads(f.read_text())
        truth = [r["attacking_team"] for r in sorted(m["data"]["rounds"], key=lambda r: r["id"])]
        rounds = sorted(_strip_synthetic_fields(m)["data"]["rounds"], key=lambda r: r["id"])
        got = infer_attackers(rounds)
        agree += sum(a == b for a, b in zip(got, truth))
        total += len(truth)
    assert agree / total > 0.95


def test_loads_real_shaped_json_with_missing_fields(synth_dir, tmp_path):
    """Real v4 data lacks the synthetic convenience fields and sometimes has nulls."""
    raw = tmp_path / "raw"
    raw.mkdir()
    for f in list((synth_dir / "raw").glob("*.json"))[:2]:
        m = _strip_synthetic_fields(json.loads(f.read_text()))
        r0 = m["data"]["rounds"][0]["stats"][0]
        r0["economy"]["weapon"] = None          # no weapon recorded
        r0["economy"]["armor"] = None
        r0["ability_casts"] = {"grenade": None, "ability_1": 1, "ability_2": 0, "ultimate": None}
        m["data"]["kills"][0]["weapon"] = None   # ability kill
        (raw / f.name).write_text(json.dumps(m))
    t = load_matches(raw.glob("*.json"), focus_puuid="sq-0")
    assert set(t["player_rounds"].team.unique()) == {"Focus", "Opponent"}
    assert (t["kills"].weapon == "Ability/Other").sum() >= 1
    assert t["rounds"].attacking_team.isin(["Focus", "Opponent"]).all()


def test_revive_does_not_break_pipeline(synth_dir, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    f = next((synth_dir / "raw").glob("*.json"))
    m = json.loads(f.read_text())
    ks = m["data"]["kills"]
    first = ks[0]
    # victim gets revived and dies again 20 s later in the same round
    again = copy.deepcopy(first)
    again["time_in_round_in_ms"] += 20_000
    ks.insert(1, again)
    (raw / f.name).write_text(json.dumps(m))
    with pytest.warns(UserWarning):
        t = load_matches(raw.glob("*.json"), focus_puuid="sq-0")
    k = M.enrich_kills(t)
    pr = M.player_round_flags(t, k)
    assert not pr.duplicated(["match_id", "round", "puuid"]).any()
    assert k.focus_alive.between(0, 5).all()


def test_focus_player_on_red_team(synth_dir, tmp_path):
    """Focus relabelling must work whichever colour the tracked player had."""
    raw = tmp_path / "raw"
    raw.mkdir()
    for f in (synth_dir / "raw").glob("*.json"):
        (raw / f.name).write_text(f.read_text())
    opp = json.loads(next(raw.glob("*.json")).read_text())["data"]["players"][-1]["puuid"]
    t = load_matches(raw.glob("*.json"), focus_puuid=opp)
    team = t["match_players"].set_index(["match_id", "puuid"]).team
    assert (team.xs(opp, level="puuid") == "Focus").all()


class FakeClient:
    def __init__(self, matches):
        self.matches, self.calls = matches, []

    def get(self, path, params=None):
        self.calls.append((path, params))
        if "/v4/matches/" in path:
            s, n = params["start"], params["size"]
            return {"status": 200, "data": self.matches[s:s + n]}
        mid = path.rsplit("/", 1)[-1]
        return {"status": 200, "data": next(m for m in self.matches if m["metadata"]["match_id"] == mid)}


def test_fetch_caches_and_writes_focus(synth_dir, tmp_path):
    ms = [json.loads(f.read_text())["data"] for f in sorted((synth_dir / "raw").glob("*.json"))]
    c = FakeClient(ms)
    out = fetch("Aryan", ms[0]["players"][0]["tag"], count=4, data_dir=tmp_path, client=c, log=lambda *_: None)
    assert out["saved"] == 4 and out["puuid"] == "sq-0"
    assert json.loads((tmp_path / "focus.json").read_text())["puuid"] == "sq-0"
    again = fetch("Aryan", ms[0]["players"][0]["tag"], count=4, data_dir=tmp_path, client=c, log=lambda *_: None)
    assert again["saved"] == 0 and again["already_had"] == 4


def test_build_and_report(synth_dir, tmp_path):
    from valdash.report import render
    res = build(synth_dir)
    assert len(res.squad) == 5 and res.validation is not None
    p = render(res, tmp_path / "r.html")
    html = p.read_text()
    assert "plotly" in html and "VALORANT squad performance" in html


def test_trade_window_changes_results(synth_dir):
    a = build(synth_dir, trade_window_ms=2000).team.set_index("metric").loc["Traded-death %", "value"]
    b = build(synth_dir, trade_window_ms=5000).team.set_index("metric").loc["Traded-death %", "value"]
    assert a < b
