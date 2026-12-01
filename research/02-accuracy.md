# 02 — Accuracy & Aim Metrics for a VALORANT Performance Dashboard

Research date: 2026-11-30. Scope: what experts track for accuracy/aim, how to compute it from Riot match JSON, benchmarks, weapon mechanics, academic grounding, and statistical treatment. Research only; nothing built.

Confidence markers: **[V]** verified from a primary/near-primary source fetched today; **[S]** secondary source (press/guide); **[A]** anecdotal/self-reported; **[U]** uncertain/inferred, needs verification against real data before use.

---

## 0. Key takeaways (TL;DR)

1. **VALORANT HS% is hit-based, not kill-based.** Stat sites compute headshots / (headshots + bodyshots + legshots) over *hits*. CS:GO/HLTV HS% is the share of *kills* finished by a headshot, which is why CS numbers look much larger. Don't compare them. [S] (vlr.gg thread 1365054; Leetify glossary uses the same hit-based definition for CS)
2. **The Riot match JSON has no "shots fired".** `DamageDto` gives per-receiver, per-round `headshots`, `bodyshots`, `legshots`, `damage`. True hit accuracy (hits/shots) and first-bullet accuracy cannot be computed from the public API. Anything branded "accuracy" in the dashboard must be "hit distribution". [V]
3. **HS% depends heavily on weapon and agent.** Per-weapon averages range from ~18% (Ares) to ~33% (Vandal/Sheriff) on one aggregator; agent averages range ~20% (Tejo/Raze) to ~32% (Clove/Reyna). Always show per-weapon HS% or a weapon-mix-adjusted HS%. [S]
4. **HS% rises with rank, but slowly and noisily.** One Blitz-derived table (E6A3, 2023) gives Vandal HS% ~12% Iron → ~29% Radiant; Phantom ~11% → ~25%. Pros at Champions 2026 ranged 19–38% (mean ~27% across 20 players). [S]
5. **HS% is a weak predictor of winning on its own.** A small study of 292 top-leaderboard Tracker profiles found HS% less predictive of RR than other stats. Coaches/pros stress crosshair placement, time-to-damage, opening-duel success, and K/D/KAST. [S/A]
6. **Use shrinkage.** A single match gives ~40–120 hits, so a ±5–10 pp interval. Use Beta-Binomial empirical Bayes per weapon (and per rank tier) plus Wilson/Jeffreys intervals. Show "low sample" flags below ~100 hits per weapon.

---

## 1. Data available in Riot's match JSON (val-match-v1)

Source: Riot val-match-v1 DTO mirror (glama.ai riot-docs). [V]

| DTO | Accuracy-relevant fields |
|---|---|
| `PlayerStatsDto` (`players[].stats`) | `score` (total combat score), `roundsPlayed`, `kills`, `deaths`, `assists` |
| `RoundResultDto` | `roundNum`, `winningTeam`, `roundResultCode`, `playerStats[]` |
| `PlayerRoundStatsDto` | `puuid`, `kills[]`, `damage[]`, `score` (round combat score), `economy`, `ability` |
| `DamageDto` | `receiver` (PUUID), `damage`, `legshots`, `bodyshots`, `headshots` |
| `KillDto` | `timeSinceGameStartMillis`, `timeSinceRoundStartMillis`, `killer`, `victim`, `victimLocation`, `assistants[]`, `playerLocations[]`, `finishingDamage` |
| `FinishingDamageDto` | `damageType` (e.g., Weapon/Ability/Bomb/Melee [U exact enum]), `damageItem` (weapon UUID or ability slot), `isSecondaryFireMode` (e.g., ADS/alt-fire) |
| `EconomyDto` | `loadoutValue`, `weapon` (UUID), `armor`, `remaining`, `spent` |

**Critical gaps for accuracy analytics:**
- **No shots fired** → no hit%, no spray accuracy, no first-bullet accuracy. [V]
- **`DamageDto` has no weapon field.** Damage is aggregated per receiver per round, so per-weapon HS% must be approximated. Options: (a) the round's `economy.weapon` (the weapon bought/held at round start; wrong after pickups or switching to a sidearm), or (b) the killing weapon from `finishingDamage.damageItem` for rounds with kills. Both are heuristics. [U] Third-party APIs (e.g., HenrikDev) may expose richer per-event data; verify before relying on it.
- **Ability damage** may appear in `DamageDto.damage` without any shot counts (e.g., Raze nades, Sova shock darts). Damage-based metrics then include utility damage, but hit counts do not. Treat `damage` and hit counts as separate quantities. [U]
- **Shotgun pellets:** unclear whether each pellet counts as a separate "shot hit". Likely yes, which would inflate hit counts for Judge/Bucky/Shorty. [U]
- No crosshair angles, view vectors, or velocity per shot → Leetify-style crosshair placement, counter-strafe %, and time-to-damage cannot be computed directly. `playerLocations[]` in `KillDto` gives positions and `viewRadians` *at kill time only* [U field name], which supports kill-moment geometry (distance, angle) only.

---

## 2. Metrics catalogue

Notation per player p over a set of rounds R: `H = Σ headshots`, `B = Σ bodyshots`, `L = Σ legshots` from `DamageDto` entries where the player is the dealer and `receiver` is an enemy. `N = H + B + L` (total hits).

| # | Metric | Formula | Fields needed | Interpretation | Pitfalls |
|---|---|---|---|---|---|
| 1 | **Headshot % (HS%)** | `H / N` | `damage[].headshots/bodyshots/legshots` | Share of hits landing on the head. A proxy for crosshair placement and precision. | Hit-based, not shot- or kill-based. Weapon-mix sensitive (Odin/Ares/Judge/Phantom sprays lower it). Includes eco/pistol rounds. Filter `receiver` to enemies only (exclude teammate damage, if present [U]). Small n. |
| 2 | **Bodyshot %** | `B / N` | same | Residual. High with spray weapons/Operator. | Same as above. |
| 3 | **Legshot %** | `L / N` | same | High leg% suggests low crosshair placement or spraying while target crouches/jumps. | Some leg hits are from the first bullets of sprays at long range. Noisy. |
| 4 | **Per-weapon HS%** | `H_w / N_w` for weapon class w | `damage[]` + weapon attribution (`economy.weapon` or `finishingDamage.damageItem`) | Fair comparison across players. | Attribution heuristic (see §1). Need ≥100 hits per weapon to be readable. |
| 5 | **Weapon-mix-adjusted HS% (HS+ / index)** | `Σ_w N_w·(HS_w / μ_w) / N`, or `observed H / expected H`, where `expected H = Σ_w N_w·μ_w` and μ_w is the population HS% for weapon w (ideally per rank) | as #4 + reference table | 1.00 = average for the weapons used. Removes the "I play Odin" bias. | Depends on a good reference μ_w. Use the §4 weapon table as a starting prior. |
| 6 | **ADR (damage per round)** | `Σ damage dealt to enemies / roundsPlayed` | `damage[].damage`, `stats.roundsPlayed` | Overall output. Pros ~100–160. | Includes ability damage [U]. Overkill damage capped? Likely capped at remaining HP [U]. |
| 7 | **Damage received per round (DRR)** | `Σ damage where receiver = p / rounds` | all players' `damage[]` | Exposure measure. | Needs a pass over all players' damage lists. |
| 8 | **Damage delta (DDΔ) per round** | `(dealt − received) / rounds` | #6 + #7 | Positive = winning trades on balance. Tracker.gg shows this. A clustering study found high DDΔ marks "balanced" high-RR players. | Role-dependent (entries take more damage). |
| 9 | **K/D** | `kills / deaths` | `stats.kills/deaths` | Duel outcome summary. | Unbounded when deaths=0. Prefer `(K+1)/(D+1)` or KPR/DPR in charts. |
| 10 | **KPR / DPR** | `kills/rounds`, `deaths/rounds` | stats | Per-round rates, comparable across match lengths. | — |
| 11 | **ACS (Average Combat Score)** | `stats.score / roundsPlayed` (Riot computes the score) | `stats.score`, `roundsPlayed` | Composite of damage, kills (weighted by enemies alive), multikills, and non-damage assists. Avoid re-deriving it, just read it. | Rewards damage/frags, not objective or trading. Role-biased (duelists higher). Riot staff said ACS does not affect MMR [S]. |
| 12 | **Headshot-kill % (CS-style)** | `#kills where final hit was a headshot / kills` | Not directly available. `finishingDamage` lacks a body-part flag [U] | Comparable to HLTV HS%. | Probably not computable from the public API. Approximate it only if a kill round's damage entry to the victim has headshots>0 [U heuristic]. |
| 13 | **Hits per kill** | `N / kills` | damage + kills | Efficiency proxy (a Vandal one-tap = 1 hit). Lower means more lethal hits. | Assist/trade dynamics. Weapon dependent. |
| 14 | **Damage per hit** | `Σ damage / N` | damage | Proxy for hit quality × weapon power. | Weapon mix and range falloff. Ability damage inflates it [U]. |
| 15 | **Opening (first) duel success, FKSR** | `FK / (FK + FD)` per player, where FK/FD = first kill / first death of the round (min `timeSinceRoundStartMillis`) | `kills[]` per round | "Aim under pressure" at the round's most valuable duel. Pro top values ~0.60–0.68. | Role selection: entries take more opening duels. Report together with the aggression rate. |
| 16 | **Opening aggression rate (AR)** | `(FK + FD) / rounds` | same | How often the player is in the first duel. Pro duelists ~0.39–0.44. | — |
| 17 | **Duel win rate (all duels)** | `kills / (kills + deaths)` approx., or pair killer/victim events within a time window | kills[] | Simple duel proxy. | Trades and multi-person fights muddy "duels" [U definition]. |
| 18 | **KAST** | `% rounds with a Kill, Assist, Survived, or Traded` (traded = killer of p dies within ~3–5 s [U window; vlr/tracker use about 3 s]) | kills[], assistants[], timestamps | Consistency. Strong predictor of win rate in the 292-profile study. | Trade window is a convention. |
| 19 | **Multikill rounds (2K–5K)** | counts per round | kills[] | Impact. | — |
| 20 | **Pressure splits** | Any of #1, #6, #15 split by: pistol vs gun rounds (by `loadoutValue`), eco vs full-buy, man-advantage state, clutch (1vX), late-round | economy, kill timestamps | Experts' "accuracy under pressure". Compare HS% in clutch/opening duels with the player's baseline. | Small n; must shrink (see §6). |
| 21 | **Kill distance / engagement range** | Euclidean distance killer→victim from `playerLocations` and `victimLocation` (game units; ~100 units ≈ 1 m [U]) | KillDto locations | Shows range profile. Interacts with falloff (Phantom/Spectre) and HS%. | Only at kill time. |

**Metrics that experts value but the public API cannot provide:** shot accuracy (hits/shots), first-bullet accuracy, spray accuracy, counter-strafe %, crosshair placement angle, time-to-damage (TTD), reaction time. Leetify (CS) defines these from demo files. VALORANT has no public demo/replay data for such parsing [U, verify]. Possible substitutes: an Aim Lab/KovaaK's import, or the time from round start to first kill (a weak proxy). Flag these in the UI as "not available from Riot API".

### 2.1 ACS / combat score components [S]
- Damage: +1 per point dealt.
- Kill: 150 / 130 / 110 / 90 / 70 points when 5 / 4 / 3 / 2 / 1 enemies are alive before the kill (worth more earlier in the round).
- Multikill bonus within a round: +50 for 2K, +100 for 3K, +150 for 4K, and per Tracker an ace adds +200 [S; the 5K value is from one source].
- Non-damaging assist (flash/stun/reveal/heal that leads to a kill): +25.
- Plant/defuse: 0.
- ACS = total score / rounds. Example: 8,088 over 26 rounds gives 311.
- ACS bands (esports.net): 150–200 average, 200–250 above average, 250–300 strong, 300+ MVP-level. Role ranges: Sentinel 140–190, Controller 150–200, Initiator 155–205, Duelist 165–215 [S; unsourced heuristics].

### 2.2 Leetify's (CS2) aim-metric definitions, a model for future data sources [V]
- *Accuracy (Enemy Spotted)*: hits / shots fired while an enemy is visible (excludes spam into smokes/walls).
- *Head Accuracy*: head hits / all hits on enemies (AWP excluded). Same idea as VALORANT HS%, and the exclusion of snipers is a useful precedent.
- *Counter-Strafing*: share of rifle shots (with an enemy spotted, not crouched) fired at velocity < 34% of the weapon's max speed.
- *Spray Accuracy*: hit rate inside sprays (3+ consecutive shots) with an enemy spotted.
- *Crosshair Placement*: median angle moved from first sighting to first damage (lower is better).
- *Time to Damage*: median time from first sighting to first damage, capped at 1 s. Leetify says explicitly that it is **not** reaction time.

---

## 3. Benchmarks

### 3.1 HS% by rank (Vandal / Phantom) [S, dated]
Source: KJC eSports article (June 2023), citing Blitz.gg Episode 6 Act 3 data. Methodology is not described, so the table is indicative only.

| Rank | Vandal HS% | Phantom HS% |
|---|---|---|
| Iron | 12.3 | 10.9 |
| Bronze | 14.3 | 12.4 |
| Silver | 16.7 | 14.4 |
| Gold | 18.8 | 16.3 |
| Platinum | 20.6 | 18.1 |
| Diamond | 22.4 | 19.6 |
| Ascendant | 24.3 | 21.3 |
| Immortal | 26.9 | 23.3 |
| Radiant | 28.9 | 25.2 |

Observations: the curve is monotonic, gaining roughly 2 pp per tier. The Phantom sits about 2–4 pp below the Vandal at every rank.

### 3.2 HS% by weapon, all ranks, Competitive (metabot.gg, "updated 11-30-2026") [S, U methodology]
Sheriff 33.4, Vandal 33.3, Bandit 33.0, Guardian 33.0, Ghost 32.4, Warden 32.1, Phantom 30.5, Classic 30.2, Bulldog 30.2, Marshal 30.1, Outlaw 28.1, Operator 27.5, Shorty 26.9, Stinger 26.8, Spectre 25.2, Frenzy 25.2, Bucky 23.0, Judge 20.8, Odin 20.0, Ares 18.0.
- **Caveat [U]:** these levels (~30% for rifles) are well above the Blitz rank table (Vandal 12–29%) and the community reports (Immortals at ~15–25%). Possible causes: a different HS% definition (kill-based?), a sample skewed toward high-rank users of the site, or post-2023 meta drift. The *relative ordering* by weapon is the useful part: precision/one-tap guns are high; sprays, heavy guns, and shotguns are low.
- Bandit and Warden appear as newer weapons not covered elsewhere in this research [U]. Verify against the live valorant-api weapons list.

### 3.3 HS% by agent (metabot.gg, all ranks) [S, same caveat]
Highest: Clove 31.8, Reyna 31.6, Waylay 31.5, Jett 31.4, Astra 31.0. Lowest: Tejo 19.6, Raze 21.0, KAY/O 22.2, Miks 22.5, Killjoy 23.0. Takeaway: agent HS% reflects weapon/utility mix (Raze nades/shotguns, sentinel turret damage, etc.), so do not rank players across agents by raw HS%.

### 3.4 Pro benchmarks — VALORANT Champions 2026 (Shanghai), 20 players from G2 / Liquid / Vitality / 100T [S]
Source: thespike.gg (updated 2026-10-21).

| Stat | Min | Mean | Max |
|---|---|---|---|
| ACS | 144 | 202 | 253 |
| K/D | 0.63 | 1.01 | 1.58 |
| ADR | 99.7 | 133.6 | 160.0 |
| HS% | 19% | 27.2% | 38% |
| First kills (event total) | 1 | 6.5 | 16 |

The article names the top event HS% as ~41–42% (Xeus, Yuicaw); this is not verifiable from the tables. Older press coverage reports ScreaM as the HS% leader at Masters Reykjavik 2021. The vlr.gg community notes that several star players (leaf, zekken, Derke) run low-20s HS% [A]. **Pro HS% spans ~20–40%; elite impact is possible at ~20%.**

### 3.5 Opening duel benchmarks (VCT leagues, community analysis, ≥250 rounds) [A/S]
- First Kill Success Rate (FK/(FK+FD)): top players ~0.60–0.61 (Derke, aspas); Demon1 0.68 at Champions 2023.
- Aggression rate ((FK+FD)/rounds): high-entry duelists ~0.39–0.44.

### 3.6 Other benchmarks
- Osu (pro) at 35.4% HS was cited as top ~2% of players (Red Bull guide; date unclear) [S].
- Self-reported HS% (vlr.gg thread, ~4 years old): medians ~21% Bronze/Silver and ~25–27% Gold–Immortal. The data plateau above Plat and are very noisy [A].
- Example of a low-HS winner: a Diamond 2 player at 9.2% HS (76.5% body, 13.6% leg) over 33 matches. Tracker put him in the bottom 5% for HS% but the top 5% for win rate (Odin/Phantom user) [S, dotesports 2023]. This is a useful cautionary example for UI copy.
- Rank distribution (Nov 2026, V26 Act 6, esportstales from the Riot API): Iron 4.3%, Bronze 14.1%, Silver 19.2%, Gold 22.3%, Plat 19.1%, Diamond 12.9%, Ascendant 6.5%, Immortal 1.4%, Radiant 0.04% [S]. Useful for percentile maps.
- **Gap:** no current, methodologically transparent per-rank HS%/ADR/ACS table was found. Recommendation: build our own reference distribution from ingested matches (per rank × weapon × agent), and seed priors from §3.1–3.2.

---

## 4. Weapon mechanics

### 4.1 Damage table (valorant-api.com, fetched 2026-11-30) [V for the API's current data; the API may lag the newest patch]

| Weapon | Range (m) | Head | Body | Leg | Fire rate (hip / ADS) | First-bullet spread (hip / ADS)* |
|---|---|---|---|---|---|---|
| Vandal | 0–50 | 160 | 40 | 34 | 9.75 / — | 0.25 / 0.1575 |
| Phantom | 0–20 | 156 | 39 | 33.15 | 11 / 9.9 | 0.20 / 0.11 |
| Phantom | 20–50 | 140 | 35 | 29.75 | | |
| Spectre | 0–15 | 78 | 26 | 22.1 | 13.33 / 12.0 | 0.40 / 0.25 |
| Spectre | 15–30 | 66 | 22 | 18.7 | | |
| Spectre | 30–50 | 60 | 20 | 17 | | |
| Sheriff | 0–30 | 159.5 | 55 | 46.75 | 4 / n/a | 0.25 / n/a |
| Sheriff | 30–50 | 145 | 50 | 42.5 | | |
| Ghost | 0–30 | 105 | 30 | 25.5 | 6.75 / n/a | 0.30 / n/a |
| Ghost | 30–50 | 87.5 | 25 | 21.25 | | |
| Classic | 0–30 | 78 | 26 | 22.1 | 6.75 | 0.40 / n/a |
| Classic | 30–50 | 66 | 22 | 18.7 | | |
| Guardian | 0–50 | 195 | 65 | 48.75 | 5.25 / 5.25 | 0.10 / −1 |
| Marshal | 0–50 | 202 | 101 | 85.85 | 1.5 / 1.2 | 1.0 / −1 |
| Operator | 0–50 | 255 | 150 | 120 | 0.6 / 0.6 | 5.0 / −1 |
| Odin | 0–30 | 95 | 38 | 32.3 | 12 / 15.6 | 0.80 / 0.79 |
| Odin | 30–50 | 77.5 | 31 | 26.35 | | |

*`firstBulletAccuracy` is likely a spread angle in degrees (lower = more accurate). −1 in ADS appears to mean "no first-shot spread when scoped", consistent with the wiki's statement that Guardian/Marshal/Outlaw/Operator are perfectly accurate on the first scoped shot [U on exact units]. Leg damage is 0.85× body; game damage is rounded down per the wiki.

**Patch drift example:** PC Gamer's April 2020 table lists Vandal 156/39/33, Vandal fire rate 9.25, Phantom falloff at 15/30 m with 124 head at 31–50 m, Operator leg 127, and Sheriff head 160. All differ from today's data. **Store weapon stats keyed by game version (`matchInfo.gameVersion`) and pull them from valorant-api rather than hard-coding.**

### 4.2 Why HS% differs by weapon
- **Head multiplier:** Vandal/Phantom are 4× body; Spectre/Classic/Sheriff ~3×; Operator only 1.7× (body already lethal). Snipers reward body shots, so sniper HS% is structurally lower and less meaningful. Exclude it as Leetify does for the AWP.
- **One-tap thresholds:** with 150 effective HP (100 + heavy shield), Vandal (160) kills with one head hit at any range; Phantom does only within 20 m (140 beyond); Guardian (195) and Sheriff (≤30 m) also one-tap. One-tap guns encourage head-aiming. [Armor absorption has changed in patches, e.g., the newer regen shields; verify the current rules [U].]
- **Spray weapons** (Spectre, Odin, Ares, Phantom sprays): recoil climbs, and players often aim center-mass, so body hits rise.
- **Shotguns:** multiple pellets and close range spread hits across body parts. Hit counts may be per pellet [U].
- **Ability damage** carries no body-part split, so it lowers HS% for some agents (Raze, KAY/O).

### 4.3 Accuracy mechanics (moving, first shot, recovery) [V/S]
- Most guns have a first-shot spread; ADS reduces it. Spread grows with sustained fire up to a cap and resets after a pause; the Ares is the exception and tightens while firing. Crouching reduces spread. (Valorant Fandom wiki)
- Moving inaccuracy scales crouch-walk < walk < run < airborne; it ramps with acceleration and drops with deceleration. Landing from a jump adds about 7° of spread for 0.225 s. Moving shots are nearly uniformly random within the cone. (wiki)
- Patch 2.02 (Feb 2021) raised rifle moving error: running 3.75→5.0, walking 0.8→1.1, crouch-walking 0.3→0.8 (TheGameHaus) [S]. Values may have changed since.
- Riot dev (Riot_Classick, 2020) explained that running is meant to be unreliable for non-shotguns, walking allows only a few accurate shots, and counter-strafing is the fastest way to accuracy. Community tests on the Phantom shared in that thread: counter-strafe run→fully stopped in ~0.160 s, versus ~0.170 s with a walk bound to mouse1 (devtrackers.gg) [V for the post].
- Tagging (being hit) slows targets by 72.5% briefly (wiki) [S]. This partly explains why first-hit advantage dominates duels.

---

## 5. Expert, coach, and analyst takeaways

1. **Crosshair placement is the #1 aim skill.** Red Bull's aiming guide calls head-height placement the single most important aiming habit. A Radiant coach (Jollztv, via Dot Esports) teaches pre-placing at head level on likely angles and accounting for recoil kick. Pros cited for minimal crosshair movement: Demon1 (commits to edges) and TenZ. → Dashboard: HS% (and per-weapon HS%) is the closest available proxy for placement, but read it with the context below. [S]
2. **HS% is context, not a target.** In community/pro-player discussions on vlr.gg, the consensus is that HS% must be read alongside time-to-kill, role, weapon, and overall impact. Some pros deliberately body-shot when it kills faster (e.g., the Vandal beyond about 15 m on a spraying target). Odin/Phantom/Operator/utility users naturally score lower. HS% that is low *and* paired with poor K/D/ADR is the warning sign. [A]
3. **Per-gun HS% beats overall HS%.** Players repeatedly note that weapon choice skews the total; Leetify excludes AWPs from head accuracy. [A/V]
4. **Stats guide review; they don't replace it.** Red Bull suggests using stats to pick what to review in VODs (positioning, aim, decisions) and to set goals, then re-checking them. A bottom-60% HS% percentile is treated as a cue for aim training. [S]
5. **Movement discipline matters.** Shooting while running is designed to be unreliable; plant your feet or counter-strafe. Experts emphasize this because it is the top source of "missed" first bullets. We cannot measure it from the API, so it can only be a guidance tooltip. [V/S]
6. **Opening duels and trading carry outsized value.** Analysts track FK/FD, first-kill success rate, and KAST. In the 292-profile ML study, KAD, KAST, and deaths per match were the top win-rate predictors, while HS%, ACS, and average damage were weaker. [S]
7. **TTD ≠ reaction time.** Leetify stresses that time-to-damage mixes reaction, placement, accuracy, and fire rate. If we ever ingest aim-trainer data, keep these concepts separate. [V]
8. **Gaps:** I couldn't find a primary-source statement from Woohoojin, Sero, or Aim Lab/KovaaK's coaches specifically on dashboard metrics in the time available. Their widely known emphasis on crosshair placement and on not chasing HS% matches the above but is **unverified here [U]**.

---

## 6. Academic research (aim / FPS performance)

| Paper | Authors, venue, year | Relevance |
|---|---|---|
| *Assessment of human expertise and movement kinematics in first-person shooter games* | Donovan, Saul, DeSimone, Listman, Mackey, Heeger — Frontiers in Human Neuroscience 16:979293, 2022. https://pmc.ncbi.nlm.nih.gov/articles/PMC9744923 | Aim Lab data from 32 pro/semi-pro players (4 VALORANT). Speed–accuracy tradeoff per task; proposes a "motor acuity" skill measure. Higher acuity correlated with faster RT, lower landing variability, and earlier shots. Fitts's law fits within a task but not across tasks. → Accuracy must always be read jointly with speed; don't show HS% without a speed/impact context. |
| *A Case Study of First Person Aiming at Low Latency for Esports* | Spjut, Boudaoud, Kim (NVIDIA) — CHI 2021 workshop; arXiv 2105.10498 | 8 ms of extra latency (12→20 ms) raised median task time by 182 ms (p<0.005, d≈0.32), with large individual variation. → Hardware/latency confounds aim stats. |
| *Latency of 30 ms Benefits First Person Targeting Tasks More Than Refresh Rate Above 60 Hz* | Spjut, Boudaoud, Binaee, Majercik, McGuire, Luebke, Kim — SIGGRAPH Asia 2019 (NVIDIA) https://research.nvidia.com/publication/2019-11_latency-30-ms-benefits-first-person-targeting-tasks-more-refresh-rate-above-60 | Latency matters more than refresh rate for targeting. [authors list U] |
| *The Effects of Network Latency on the Peeker's Advantage in FPS Games* | Tokey, Chen, Mettler, Tang, Boudaoud, Kim, Spjut, Claypool — FDG 2024. https://web.cs.wpi.edu/~claypool/papers/peeker-fdg-24/paper.pdf | The defender's latency drives the peeker's advantage; at 60 ms defender latency, peekers win ~28–31% more encounters. → Duel win rate and opening-duel stats are partly network/role artifacts. |
| *Valuing Player Actions in Counter-Strike: Global Offensive* | Xenopoulos, Doraiswamy, Silva — IEEE Big Data 2020; arXiv 2011.01324 | Win-probability-based action valuation; a template for a "duel value added" metric beyond raw accuracy. |
| *ESTA: An Esports Trajectory and Action Dataset* | Xenopoulos, Silva — 2022; arXiv 2209.09861 | Large CS:GO event dataset with parsed damage/shots; shows the schema richness VALORANT lacks. |
| *Winning duels in VALORANT, a visualization of optimal positioning* | DeMars DeRover — MIT Sloan Sports Analytics Conference 2026 research paper | ML models of gunfight difficulty from positions → expected duel win probability → over/under-performance vs expectation (used for NRG player development). → Strong model for a "duel win rate vs expected" metric using `playerLocations`. Full paper not read [U details]. |
| *Round Outcome Prediction in VALORANT Using Tactical Features from Video Analysis* | Hayakawa, Shimari, Yamasaki, Hoshikawa, Tsuchida, Matsumoto — arXiv 2510.17199 (2025) | 29.5k pro rounds; minimap + tactical events reach ~81% accuracy. No aim features. Context only. |
| *VALORANT Ranked Analysis* (non-peer-reviewed portfolio) | Taro Iyadomi, 2025 | 292 Tracker profiles; HS%, ACS, and ADR were less predictive of RR/win rate than KAD/KAST/deaths; a cluster with high HS% and low game sense showed up. Small, biased sample [S]. |
| *Interval Estimation for a Binomial Proportion* | Brown, Cai, DasGupta — Statistical Science 16(2), 2001. https://projecteuclid.org/euclid.ss/1009213286 | Wald intervals behave badly; Wilson or Jeffreys are recommended for small n, Agresti–Coull for larger n (from established literature; the page itself was not retrievable today) [U fetch]. |

---

## 7. Statistical recommendations

### 7.1 Sampling reality
- A competitive match gives roughly 40–120 enemy hits per player (an estimate: ~100–160 ADR × ~22 rounds ÷ ~30–40 dmg/hit) [U, verify on real data].
- For p≈0.20 the binomial SE is √(p(1−p)/n): n=50 → ±5.7 pp SE (95% CI ≈ ±11 pp); n=200 → ±2.8 pp (CI ±5.5 pp); n=1,000 → ±1.3 pp. **A single-match HS% cannot distinguish Gold from Immortal (gap ~8 pp).**
- Hits are not independent (clustered within duels and sprays), so the effective n is smaller. Treat the CIs as optimistic and consider a duel-level bootstrap.

### 7.2 Shrinkage (Beta-Binomial empirical Bayes)
Following Robinson's batting-average approach:
1. Fit a Beta(α₀, β₀) prior to HS% across players with enough hits (e.g., ≥500), **separately per weapon class and ideally per rank tier**. Use maximum likelihood (or the beta-binomial likelihood across all players). Method of moments is fine as a quick start.
2. Posterior mean: `HS_EB = (H + α₀) / (N + α₀ + β₀)`. The prior acts as pseudo-counts.
3. Credible interval: quantiles of Beta(α₀ + H, β₀ + N − H) (`scipy.stats.beta.ppf`).
4. Approximate prior strength: if the population HS% for the Vandal at a given rank has mean μ≈0.20 and between-player SD≈0.04, then α₀+β₀ = μ(1−μ)/σ² − 1 ≈ 99, so about 100 pseudo-hits. A player then needs roughly 100+ hits before their own data dominates [U illustrative; estimate from real data].
5. Extension: beta-binomial regression with weapon/agent/rank covariates (Robinson 2016) yields the expected HS% per context directly, giving a "HS% over expected" metric (§2 #5).

### 7.3 Intervals and thresholds
- Use **Wilson** (or Jeffreys) intervals for raw proportions: HS%, FKSR, KAST, win rate. Avoid Wald.
- Suggested UI thresholds [heuristic]: hide or grey out per-weapon HS% below 50 hits; label "low confidence" between 50 and 200; "stable" above ~500.
- Opening duels: FKSR needs ≥30–50 opening duels before it's readable. The pro analysis used ≥250 rounds.
- Trends: rolling windows by hit count (e.g., last 500 hits) rather than last N matches. Alternatively, an exponentially weighted Beta update (decay the old counts).

### 7.4 Normalization and filtering
- Report per-weapon HS% and a weapon-mix-adjusted index (observed/expected).
- Exclude or separate: Operator/Marshal/Outlaw (snipers), shotguns, Odin/Ares, ability damage, and pistol/eco rounds (`loadoutValue` thresholds, e.g., <2,000 eco, ≥3,900 full buy [U, pick from economy data]).
- Use per-round rates (ADR, KPR) rather than per-match totals; normalize for overtime.
- Version-key everything (`gameVersion`/patch) because weapon stats drift.
- Compare against same-rank, same-weapon reference distributions (percentiles). The global rank distribution (§3.6) helps convert to population percentiles.

### 7.5 Validation ideas
- Split-half reliability (odd vs even matches) of each metric. Spearman–Brown then gives the number of matches needed for reliability ≥0.7.
- Check the correlation of each metric with round/match win at the same rank to show "what matters". Expect K/D, KAST, and FKSR to outrank HS%, as the literature suggests.

---

## 8. Open questions / items to verify with real data
- Do `DamageDto` hit counts include ability or teammate damage? Are pellets counted individually? Is damage capped at remaining HP?
- Is there any reliable per-weapon damage attribution in the official API (or in third-party APIs such as HenrikDev)?
- `playerLocations[].viewRadians` availability and units → it could enable a crude "kill-moment angle" metric.
- The exact `damageType` enum values.
- metabot.gg's HS% definition (why ~30% average).
- Current armor/shield absorption rules (they affect one-tap thresholds).
- Bandit/Warden weapon stats (new weapons seen on metabot.gg).

---

## Sources
- Riot val-match-v1 DTO mirror: https://glama.ai/mcp/servers/@chirpon9/riot-docs-mcp/blob/bd23bbcbe155efed4c6774a7dde0bb8020d76191/src/riot_docs/val-match-v1.md
- valorant-api.com weapons (per-weapon endpoints, fetched 2026-11-30): https://valorant-api.com/v1/weapons — e.g., Vandal https://valorant-api.com/v1/weapons/9c82e19d-4575-0200-1a81-3eacf00cf872, Phantom …/ee8e8d15-496b-07ac-e5f6-8fae5d4c7b1a, Sheriff …/e336c6b8-418d-9340-d77f-7a9e4cfe0702, Operator …/a03b24d3-4319-996d-0f8c-94bbfba1dfc7, Spectre …/462080d1-4035-2937-7c09-27aa2a5c27a7, Guardian …/4ade7faa-4cf1-8376-95ef-39884480959b, Ghost …/1baa85b4-4c70-1284-64bb-6481dfc3bb4e, Marshal …/c4883e50-4494-202c-3ec3-6b8a9284f00b, Classic …/29a0cfab-485b-f5d5-779a-b59f85e204a8
- PC Gamer weapons guide (2020, used for patch drift): https://www.pcgamer.com/valorant-guns-damage-recoil-guide
- Valorant Fandom wiki, Weapons: https://valorant.fandom.com/wiki/Weapons
- Tracker.gg ACS article: https://tracker.gg/valorant/articles/what-is-acs-in-valorant-and-how-does-it-work
- esports.net ACS explained: https://www.esports.net/wiki/guides/acs-explained-valorant/
- Red Bull stats guide: https://www.redbull.com/us-en/valorant-stats-guide
- Red Bull aiming tips: https://www.redbull.com/us-en/red-bull-campus-clutch-valorant-aiming-tips-guide
- KJC eSports HS% by rank (Blitz data): https://www.kjcesports.com/valorant/whats-a-good-headshot-percentage-in-valorant-improve-your-aim/
- metabot.gg weapon HS%: https://metabot.gg/en/valorant/weapons/headshot ; agent HS%: https://metabot.gg/en/valorant/agents/headshot
- Esports Tales rank distribution: https://www.esportstales.com/valorant/rank-distribution-and-percentage-of-players-by-tier
- The Spike, Champions Shanghai 2026 top performers: https://www.thespike.gg/valorant/news/valorant-champions-shanghai-2026-top-performers-by-stats/9073
- vlr.gg first-kill analysis: https://www.vlr.gg/274928/which-duelist-opens-the-map-best-in-vct-leagues
- vlr.gg threads: https://www.vlr.gg/post/4063770 (Does HS% matter), https://www.vlr.gg/post/4059517/how-to-improve-hs , https://www.vlr.gg/post/289534/what-is-your-hs-rate-and-rank , https://www.vlr.gg/post/1365054 (VAL vs CS HS%)
- Dot Esports, low-HS% Diamond player: https://dotesports.com/?p=958647
- Dot Esports, coaching session (Jollztv): https://dotesports.com/?p=803527
- Crosshair placement article (unsourced numeric claims, e.g., a "90% Radiant HS" figure that is implausible and should be disregarded): https://www.calcioefinanza.it/2026/03/26/crosshair-placement-in-valorant-the-skill-that-actually-matters/
- Riot dev on movement accuracy (devtrackers): https://devtrackers.gg/valorant/p/f29d0021-walking-running-accuracy-too-high
- Patch 2.02 rifle accuracy analysis: https://thegamehaus.com/valorant/patch-2-02-analysis-rifle-accuracy/2021/02/12
- Leetify stats glossary: https://leetify.com/blog/leetify-stats-glossary
- Iyadomi, VALORANT Ranked Analysis: https://taroiyadomi.netlify.app/articles/valorant_ranked_analysis
- Donovan et al. 2022: https://pmc.ncbi.nlm.nih.gov/articles/PMC9744923
- Spjut et al. 2021: https://ar5iv.labs.arxiv.org/html/2105.10498
- NVIDIA 2019 latency paper: https://research.nvidia.com/publication/2019-11_latency-30-ms-benefits-first-person-targeting-tasks-more-refresh-rate-above-60
- Tokey et al. 2024 (peeker's advantage): https://web.cs.wpi.edu/~claypool/papers/peeker-fdg-24/paper.pdf
- Xenopoulos et al. 2020: https://arxiv.org/abs/2011.01324 ; ESTA 2022: https://arxiv.org/abs/2209.09861
- DeRover, SSAC26: https://sloansportsconference.com/research-papers/winning-duels-in-valorant-a-visualization-of-optimal-positioning
- Hayakawa et al.: https://arxiv.org/html/2510.17199v1
- Robinson, empirical Bayes: https://www.r-bloggers.com/2015/09/understanding-empirical-bayes-estimation-using-baseball-statistics/ ; beta-binomial regression: https://www.r-bloggers.com/2016/05/understanding-beta-binomial-regression-using-baseball-statistics/
- Brown, Cai, DasGupta 2001: https://projecteuclid.org/euclid.ss/1009213286
