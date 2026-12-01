"""Weapon reference data.

Damage (closest range band) and fire rates from valorant-api.com as fetched by the
research agent on 2026-11-30 (research/02-accuracy.md §4.1). Costs are approximate
and only drive the synthetic economy. `hs_factor` and `tier` are synthetic-model
parameters, not game data.
"""

WEAPONS = {
    "Classic":  dict(type="Sidearm", head=78,    body=26,  leg=22.1,  rate=6.75, cost=0,    tier=0.0, hs_factor=0.9),
    "Ghost":    dict(type="Sidearm", head=105,   body=30,  leg=25.5,  rate=6.75, cost=500,  tier=0.3, hs_factor=1.1),
    "Sheriff":  dict(type="Sidearm", head=159.5, body=55,  leg=46.75, rate=4.0,  cost=800,  tier=0.45, hs_factor=1.15),
    "Spectre":  dict(type="SMG",     head=78,    body=26,  leg=22.1,  rate=13.33, cost=1600, tier=1.0, hs_factor=0.8),
    "Bulldog":  dict(type="Rifle",   head=116,   body=35,  leg=29.75, rate=9.15, cost=2050, tier=1.2, hs_factor=0.95),
    "Marshal":  dict(type="Sniper",  head=202,   body=101, leg=85.85, rate=1.5,  cost=950,  tier=0.9, hs_factor=0.7),
    "Vandal":   dict(type="Rifle",   head=160,   body=40,  leg=34,    rate=9.75, cost=2900, tier=2.0, hs_factor=1.0),
    "Phantom":  dict(type="Rifle",   head=156,   body=39,  leg=33.15, rate=11.0, cost=2900, tier=2.0, hs_factor=0.95),
    "Operator": dict(type="Sniper",  head=255,   body=150, leg=120,   rate=0.6,  cost=4700, tier=2.3, hs_factor=0.55),
}


def min_ttk_ms(weapon: str, hp: int = 150) -> float:
    """Theoretical body-shot time-to-kill: (shots-1)/rate, first shot at t=0."""
    w = WEAPONS[weapon]
    import math
    shots = math.ceil(hp / w["body"])
    return (shots - 1) / w["rate"] * 1000.0
