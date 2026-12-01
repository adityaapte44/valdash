# VALORANT Match Performance Dashboard: Research Synthesis & Build Spec

Compiled 2026-11-30 from six research reports (`research/01`–`06`, about 24k words and about 330 searches and fetches). Labels: **[V]** verified by a research agent against a fetched source, **[U]** uncertain, **[D]** a design decision for this build.

---

## 1. What the data can and cannot tell us

| Question | Answerable from match JSON? | Why |
|---|---|---|
| Hit distribution (head/body/leg) | **Yes** | `damage[]` holds headshots, bodyshots and legshots per attacker → receiver per round [V] |
| True accuracy (hits ÷ shots) | **No** | No API exposes shots fired, misses, crosshair or spray data [V] |
| Reaction time | **No** | Damage events carry no timestamp [V]. Peeker's advantage (≈71–141 ms) is larger than the 20–50 ms gaps that decide duels [V, Riot netcode blog] |
| Engagement timing | **Yes, as proxies** | Kills carry `time_in_round_ms` [V] |
| Trades, KAST, opening duels, clutches | **Yes** | Kill order and timestamps, plus `assistants[]` [V] |
| Spacing / cohesion | **Partly** | Positions of all 10 players with view angle, but **only at kills, plants and defuses**, 2D only [V] |
| Per-round utility timing | **No** | Ability casts are mostly match totals. The per-round effects fields are often empty [U] |

**Consequence for the UI [D]:** "Accuracy" means *hit placement*. "Reaction time" in-game is labelled **engagement speed (proxy)**. True reaction time is an optional external test import (schema in §6).

## 2. Data sources

| Source | Access | Use |
|---|---|---|
| Riot VAL-MATCH-V1 | Production key + RSO opt-in only. Riot does not issue personal keys for VALORANT [V] | Ideal schema; out of reach for a personal project |
| **HenrikDev v4** (`api.henrikdev.xyz`) | Free key (via their Discord), 30 req/min basic, 90 req/min advanced [V]. Unofficial; its README restricts large analytics use [V] | **Primary real-data source [D]** |
| VLR.gg (scrape or self-hosted `vlrggapi`) | No official API [V] | Pro box scores (no positions or timings) |
| Riot Open Access via GRID | Free, non-commercial VCT data [V] | Pro data, later phase |
| Replays (`.vrf`, since patch 11.06) | Format undocumented; decoders exist; policy unclear [U] | Stretch goal: the only path to true reaction time and hit rate |
| **Synthetic generator** | This repo | Development and testing. Emits HenrikDev v4-shaped JSON, so the same loader runs on real data |

## 3. Metric catalogue (what the build computes)

### 3.1 Accuracy (hit placement)
| Metric | Formula | Notes |
|---|---|---|
| HS% / BS% / LS% | location hits ÷ all hits | VALORANT counts *hits*, not kills, so it can't be compared with CS HS% [V] |
| HS% 95% CI | Wilson interval | One match is ±≈11 pts [V] |
| HS% (shrunk) | Empirical-Bayes beta-binomial toward the population prior | Stabilises small samples [V method] |
| HS% by weapon | Hits attributed to the round's primary weapon | Damage rows don't name the weapon [V], so this is an approximation |
| ADR | damage dealt ÷ rounds | |
| Benchmarks | Vandal HS% ≈12% (Iron) → ≈29% (Radiant); pros 19–38% (mean ≈27%) [V, secondary, Blitz 2023 / Champions 2026] | Display only |

### 3.2 Engagement speed (proxies, *not* reaction time)
| Metric | Formula | Validity |
|---|---|---|
| Opening duel win rate (ESR) | FK ÷ (FK + FD) | Strongest available; role-confounded [V] |
| Refrag latency | ms from a teammate's death to the player's trade kill | Mixes reaction with positioning [V] |
| Duel conversion | Of player pairs that damaged each other in a round, share the player won | No timing involved, but captures who wins exchanges [V] |
| Opening timing | `time_in_round_ms` of the player's opening duels | Mostly pace and role, shown as a distribution only [V] |

### 3.3 Team coordination
| Metric | Formula | Benchmark |
|---|---|---|
| KAST | % of rounds with a Kill, Assist, Survival or Traded death | Pros ≈65–75%; Duelist 55–65%, Controller 69–74% [V, esports.net] |
| Traded-death % | own deaths avenged within `TRADE_WINDOW_MS` ÷ deaths | Window: THESPIKE 5 s, awpy 3 s → **5000 ms, configurable [D]** |
| Trade kills / round | | |
| Isolated-death % | deaths with no living teammate within R units | Spacing has a sweet spot, not "closer is better" [V] |
| First-blood conversion | rounds won after the team got first blood ÷ those rounds | Pro ≈71% [V, Masters Berlin 2021] |
| 5v4 / 4v5 conversion | round win % from the first man-advantage or disadvantage | In CS, the 4v5 rate correlates 0.94 with round win % [V] |
| Post-plant / retake win % | | |
| Clutch (1vX) | | Top pros ≈20–25% [V] |
| Assist network | assistant → killer counts | Assist rules changed in a recent patch, so cross-patch comparisons need care [V, agent-reported] |

### 3.4 Composite profile [D]
Three sub-scores, each the mean percentile of its inputs within the player population (≥60 rounds):
- **Aim** = pct(shrunk HS%), pct(ADR)
- **Engagement speed** = pct(ESR), pct(duel conversion), pct(−median refrag latency)
- **Coordination** = pct(KAST), pct(traded-death %), pct(−isolated-death %), pct(assists/round)

Equal weights are **our proposal, not sourced**. Shown as percentile bars, not a radar, because radar shapes depend on axis order [V, StatsBomb / Significance]. Role context (Duelist vs Controller KAST) is shown next to the scores.

## 4. Pitfalls handled
Small samples (CIs + shrinkage) · eco rounds (buy-type split) · weapon mix (per-weapon HS%) · role (role benchmarks) · map/side (attack/defense split) · trade-window ambiguity (one constant) · proxies labelled as proxies.

## 5. Architecture [D]
`synth.py` / `fetch.py` (HenrikDev v4 JSON) → `normalize.py` (tidy tables: matches, match_players, rounds, player_rounds, kills, kill_assists, kill_positions, damage_events) → `metrics.py` (pure pandas, no UI) → `export.py` (dashboard datasets) → dashboard page. This follows awpy's design: one table per event type, stats as functions over the tables [V].

To switch to real data, replace the synthetic JSON with cached HenrikDev `/valorant/v4/match/{region}/{platform}/{id}` responses. Check two assumptions on the first real response: the exact sub-field names inside `damage_events`, and whether `time_in_round_in_ms` counts from the buy phase or the action phase [U].

## 6. External reaction-time import (optional)
`rt_sessions.csv`: `session_id, puuid, started_at, task (simple|choice), n_trials, median_ms, lapses_500ms, sleep_h, caffeine_mg, system_latency_ms`. Joined to matches by nearest timestamp. Reference values: simple visual reaction time ≈213–220 ms with hardware lag removed (Woods 2015); Human Benchmark median ≈273 ms including hardware lag; pros are *not* faster at simple reaction time but are at choice reaction time (Pluss 2020) [V].

## 7. Synthetic-data validation
The generator plants latent traits: HS rate, skill, reaction time, teamplay. The pipeline must recover them. Correlations are reported on the dashboard's "Model check" so you can see which proxies actually track the trait they claim to measure.
