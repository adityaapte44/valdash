import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from valdash import metrics as M
from valdash.normalize import load_matches

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module", autouse=True)
def _sample_data():
    if not (DATA / "raw").exists():
        from valdash.synth import generate
        generate(DATA, n_matches=40)


@pytest.fixture(scope="module")
def tables():
    t = load_matches(glob.glob(str(DATA / "raw" / "*.json")), focus_puuid="sq-0", strict=True)
    k = M.enrich_kills(t)
    pr = M.player_round_flags(t, k)
    return t, k, pr


def test_trade_definition_on_toy_round():
    kills = pd.DataFrame([
        dict(kill_id="a", match_id="m", round=0, t_ms=10_000, killer="r1", victim="b1", victim_team="Blue", killer_team="Red"),
        dict(kill_id="b", match_id="m", round=0, t_ms=12_500, killer="b2", victim="r1", victim_team="Red", killer_team="Blue"),
        dict(kill_id="c", match_id="m", round=0, t_ms=30_000, killer="r2", victim="b2", victim_team="Blue", killer_team="Red"),
        dict(kill_id="d", match_id="m", round=0, t_ms=36_000, killer="b3", victim="r2", victim_team="Red", killer_team="Blue"),
    ])
    tr = M.trades(kills, window_ms=5000)
    assert list(tr.kill_id_a) == ["a"]          # avenged after 2.5 s
    assert list(tr.latency_ms) == [2500]
    assert M.trades(kills, window_ms=2000).empty  # outside a 2 s window
    assert len(M.trades(kills, window_ms=7000)) == 2


def test_wilson_bounds():
    lo, hi = M.wilson(np.array([20]), np.array([100]))
    assert 0.13 < lo[0] < 0.14 and 0.28 < hi[0] < 0.29


def test_alive_counts_consistent(tables):
    _, k, _ = tables
    assert k.focus_alive.between(0, 5).all() and k.opp_alive.between(0, 5).all()
    assert ((k.focus_alive + k.opp_alive) == 10 - (k.seq + 1)).all()


def test_kast_components(tables):
    _, _, pr = tables
    # a player who died untraded with no kill/assist is not KAST
    bad = pr[pr.died & ~pr.traded & (pr.k == 0) & (pr.a == 0)]
    assert not bad.kast.any()
    assert pr[~pr.died].kast.all()


def test_proxies_recover_planted_traits(tables):
    t, k, pr = tables
    pt = M.add_shrinkage_and_percentiles(M.player_table(t, k, pr))
    truth = pd.DataFrame(json.loads((DATA / "truth.json").read_text())).set_index("puuid")
    j = pt[pt.rounds >= M.MIN_ROUNDS_POP].join(truth)
    assert M.spearman(j.hs_pct_shrunk, j.hs_rate) > 0.7
    assert M.spearman(j.isolated_death_pct, j.teamplay) < -0.6


def test_shrinkage_pulls_toward_prior(tables):
    t, k, pr = tables
    pt = M.add_shrinkage_and_percentiles(M.player_table(t, k, pr))
    a, b = pt.attrs["prior"]
    mu = a / (a + b)
    assert ((pt.hs_pct_shrunk - mu).abs() <= (pt.hs_pct - mu).abs() + 1e-12).all()
