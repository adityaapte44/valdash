# 04 — Team Coordination Metrics (VALORANT dashboard research)

Research date: 2026-11-30. Research only, nothing built.
Legend: **[V]** verified in a fetched source · **[U]** uncertain / not confirmed / my inference · **[D]** design recommendation (my proposal, not from a source).

---

## 0. TL;DR for the dashboard team

1. **Pick one trade window and make it a config constant.** Sources disagree: THESPIKE uses **5 s** [V], the awpy (CS) library defaults KAST trades to **3 s** (its standalone trade function defaults to 5 s) [V], and esports.net cites 3–4 s [V]. VLR.gg and rib.gg do not publish their window [U]. Recommendation [D]: `TRADE_WINDOW_MS = 5000` by default, user-switchable to 3000.
2. **KAST** = % of rounds with a Kill, Assist, Survival, or death that was Traded [V]. Pro benchmarks are about 65–75%, and they vary by role (see §2).
3. **Opening duels matter, but less than people think.** At Masters Berlin 2021, the team that drew first blood won about **71.4%** of rounds [V]. A CS analysis found opening kills per round correlate *less* with round win% than ADR, 4v5 conversion, or KAST [V].
4. **Riot match JSON is good enough for every metric here.** `kills[]` carries `timeSinceRoundStartMillis`, `killer`, `victim`, `assistants[]`, `victimLocation`, `playerLocations[]` (with `viewRadians`), and `finishingDamage` [V]. Ability casts are only per-match aggregates (`stats.abilityCasts`). There is no per-round cast timing, and flashes or debuffs are not logged per event [V]/[U].
5. **Assist rules changed recently** (patch 13.08/13.10, Nov 2026). You now get an assist for >10 dmg within 3 s of a teammate's kill, OR ≥50 dmg at any time, and a heal assist if the healed player kills within 10 s [V]. Assist-based metrics are therefore **not comparable across patches** [V/D].

---

## 1. Riot API fields (VAL-MATCH-V1) relevant to coordination [V]

Source: Riot val-match-v1 DTO docs, mirrored on Glama (see Sources).

| DTO | Fields we need |
|---|---|
| `MatchDto` | `matchInfo`, `players[]`, `teams[]`, `roundResults[]` |
| `PlayerDto` | `puuid`, `teamId`, `partyId` (**party = premade; useful as a coordination covariate**), `characterId`, `stats` |
| `PlayerStatsDto` | `kills`, `deaths`, `assists`, `roundsPlayed`, `score`, `abilityCasts{grenadeCasts, ability1Casts, ability2Casts, ultimateCasts}` (match totals only) |
| `RoundResultDto` | `roundNum`, `roundResult`, `winningTeam`, `winningTeamRole`, `bombPlanter`, `bombDefuser`, `plantRoundTime`, `plantPlayerLocations[]`, `plantLocation`, `plantSite`, `defuseRoundTime`, `defusePlayerLocations[]`, `defuseLocation`, `playerStats[]`, `roundResultCode` |
| `PlayerRoundStatsDto` | `puuid`, `kills[]`, `damage[]`, `score`, `economy`, `ability{grenadeEffects, ability1Effects, ability2Effects, ultimateEffects}` |
| `KillDto` | `timeSinceGameStartMillis`, `timeSinceRoundStartMillis`, `killer`, `victim`, `victimLocation{x,y}`, `assistants[]`, `playerLocations[]{puuid, viewRadians, location{x,y}}`, `finishingDamage{damageType, damageItem, isSecondaryFireMode}` |
| `DamageDto` | `receiver`, `damage`, `legshots`, `bodyshots`, `headshots` (no timestamp) |

Important caveats:
- **Positions are 2D only** (x, y, no z) and are **sampled only at kills, plant, and defuse**. There is no continuous trajectory [V]. Spatial metrics are therefore "snapshots at events".
- `DamageDto` has **no timestamp**, so you cannot rebuild the 3-second damage-assist window yourself. Use `assistants[]` as given [V/D].
- The `ability.*Effects` fields have been observed as null or sparsely populated in practice [U]. A 2021 Upcomer piece noted that the Riot API does not expose some information, such as utility assists [V, possibly outdated].
- Kills appear under the **killer's** `playerStats[].kills`. Flatten all kills of a round and sort by `timeSinceRoundStartMillis` before any sequence logic [D].
- `finishingDamage.damageType` values include `Weapon`, `Ability`, `Bomb`, `Melee`, and `Fall` [U, from community knowledge]. Ability kills are a crude "utility-damage" signal.
- Map coordinates need per-map `xMultiplier`/`yMultiplier`/`xScalarToAdd`/`yScalarToAdd` (from valorant-api.com map data) to project onto minimap images [U, community knowledge, verify in the map-data research area].

---

## 2. Metrics catalogue

Notation: round r, team T, `K_r` = list of kills in round r sorted by time t (ms since round start).

### 2.1 Trade kill / Traded death

- **Definition [V]:** A *trade* is killing the enemy who just killed your teammate (csdb.gg). A death is *traded* if a teammate kills your killer within the trade window.
- **Window:** THESPIKE uses 5 s [V]. awpy (CS2) uses 3 s for KAST and 5 s as the default in `calculate_trades` [V]. esports.net says 3–4 s [V]. VLR/rib.gg/HLTV windows are not published in any source I reached [U]. (HLTV is widely believed to use ~5 s, but this is unverified.)
- **Formula [D]:** for death d = (killer A, victim B, t_d): `traded(d) = ∃ kill k=(killer C, victim A, t_k) with team(C)=team(B), 0 < t_k − t_d ≤ W`.
  - Player **Traded Death %** = traded deaths / deaths.
  - Player **Trade Kills** (refrags) = kills k where victim A had killed a teammate of C within W before t_k.
  - Team **Untraded Death Rate** = 1 − traded deaths / deaths.
  - **Trade conversion / refrag rate** (team) = traded teammate deaths / teammate deaths that were tradeable. A simple version uses all deaths; a stricter version requires the killer to survive ≥ X ms [D].
- **Riot fields:** `kills[].killer`, `victim`, `timeSinceRoundStartMillis`, `players[].teamId`.
- **Interpretation:** Spacing quality. Low untraded-death % means players are not dying alone.
- **Pitfalls:**
  - awpy credits the "T" in KAST to the *victim* whose death was avenged. Be explicit about which perspective you use [V].
  - Ability or "bomb" kills on the killer count as trades unless you filter them [D].
  - Deaths at round end (post-time or post-spike-explosion) can't be traded, so exclude deaths in the last W ms of a lost round or flag them [D].
  - Low-elo data has far more chaotic trades, so don't compare to pro benchmarks [D].
- **Benchmarks:** No published VALORANT team traded-death % found [U]. In CS, Traded Death% correlated r = 0.67 with team round win% (17th of 37 stats). This is a moderate correlation, weaker than ADR or KAST [V, Nomiun].
- OP.GG's VALORANT replay analysis exposes "Deaths Traded", "Kills Traded Back", "Trade Conversion", and "Bait Rate" as teamplay metrics, but does not define them [V]. This is useful as a UI precedent.

### 2.2 KAST

- **Formula [V]:** `KAST% = |{rounds with ≥1 kill OR ≥1 assist OR survived OR traded death}| / rounds_played × 100`.
- **Riot fields:** kills (killer), `assistants[]`, deaths (victim), the trade logic above. Survival = player is not a victim in that round.
- **Benchmarks [V, esports.net, unverified methodology]:**
  - Good is above 65%, and 75–85% is star level.
  - By role: Duelist 55–65%, Initiator 58–67%, Sentinel 68–73%, Controller 69–74%.
  - Subtract about 5% for Premier/amateur.
- **Pitfalls:**
  - Survival is rewarded even when the player saved or did nothing. VLR users have argued it rewards "not inting" [V].
  - Assists inflate supports, and the assist rules changed in 13.08/13.10 [V].
  - In CS, KAST correlates r = 0.90 with round win%, while "rounds with a kill" alone scores 0.93 [V, Nomiun].

### 2.3 Opening duels (FK / FD)

- **Definition:** The first kill of the round (`min t` in `K_r`). The killer gets an FK and the victim gets an FD.
- **Formulas [D]:**
  - FKPR = FK / rounds.
  - FDPR = FD / rounds.
  - **FK−FD differential**.
  - **Entry success / First Blood Success Rate** = FK / (FK + FD). THESPIKE publishes "FBSR", e.g. NRG Keiko 59% on 45 FB at Masters Santiago, but does not define it [V/U].
  - **Team first-blood round win %** = rounds won where the team got the FK / rounds where the team got the FK.
  - **Opening conversion by side** (attack vs defence).
- **Benchmarks:**
  - The team with first blood won **71.39%** of rounds at Masters Berlin 2021 (rib.gg data, quick pass, no sample size given) [V].
  - Individual: mada (NRG) recorded 85 FB at a 56% success rate at Masters Santiago [V].
- **Pitfalls:**
  - The FK–win link is partly caused by economy. Control for buy type [D].
  - Analysts call opening kills "kind of overrated" in CS. Opening kills per round correlate with round win% at r = 0.87, below 4v5 conversion (0.94) [V].
  - Duelists' FD is role-driven, so normalize by role [D].
  - An "entry traded" FD (the entry dies but is refragged) is effectively positive. Report the **traded FD %** for duelists [D].

### 2.4 Man-advantage / disadvantage conversion

- **Formula [D]:** Build a state machine per round from the kill sequence, tracking (alive_T, alive_E). Then:
  - **5v4 conversion** = rounds won after the team first reached 5v4 / rounds that reached 5v4 for the team.
  - **4v5 conversion** (comeback) is the same for the disadvantaged side.
  - Generalize this to a matrix of states (n vs m), which can be plotted as a win-probability heatmap [D].
- **Riot fields:** kills sorted by time, `teamId`, `winningTeam`.
- **Benchmarks:**
  - No published VALORANT 5v4 % was found [U].
  - In CS, team 4v5 conversion correlates more strongly with round win% (r = 0.94) than 5v4 conversion (0.88) [V]. Holding on to a disadvantage separates teams more than converting an advantage.
- **Pitfalls:** Revives (Sage) and Clove's ult break monotone alive counts, so handle a victim reappearing as killer [U/D]. Defuse after an elimination also matters.

### 2.5 Clutch (1vX)

- **Formula [V/D]:** A player is the last alive on their team vs X ≥ 1 enemies. Clutch rate = clutches won / clutch attempts. THESPIKE reports clutch rate as converted / attempts, e.g. 11/44 [V].
- **Benchmarks [V, THESPIKE, VCT Americas/EMEA/Pacific, about 6 months to Sept 2026]:**
  - Top players overall sit around **20–25%** (e.g. tkzin 25.0% at 11/44, stax 19.8% at 18/91).
  - yetujey has 15.1% but a high volume (44/291).
  - Split by X when you can (1v1 >> 1v3).
- **Pitfalls:**
  - Tiny samples, so show a Wilson CI [D].
  - Spike-timed-out "wins" and saves need separate handling. Attackers who save in a 1v3 should probably count as a "save", not a failed clutch [D].
  - Clutch *frequency* is itself a negative coordination signal: the team left someone alone [D].

### 2.6 Post-plant & retake

- **Formulas [D]:**
  - **Post-plant win %** (attack) = rounds won with `plantRoundTime` present / rounds planted.
  - **Retake win %** (defence) = rounds won by defenders after the plant / rounds planted against them. A retake is won by defuse (`bombDefuser` set) or elimination before detonation (`roundResultCode`).
  - **Defuse rate** = defuses / plants against.
  - Split by man-count at plant time (alive counts derived from kills before `plantRoundTime`).
- **Benchmarks [V, Riot VCT 2023 Data Drop]:** Fnatic led VCT 2023 with a 74.8% post-plant win rate on attack and had the top defender defuse rate of 39.1%. These are team leaders, not league averages. League-average values were not found [U].
- **Spatial add-on [D]:** `plantPlayerLocations` gives all 10 positions at plant. You can compute attacker post-plant spread and defender distance-to-site at plant. This is a good "retake setup" proxy.

### 2.7 Utility coordination

- **Assist definition (current, patch 13.08/13.10, Nov 2026) [V, Dexerto]:**
  - >10 damage within 3 s before a teammate's kill → assist.
  - ≥50 damage to the victim at any time → assist.
  - Heal assist only if the healed player gets a kill within 10 s of the heal ending.
- **Debuff assists:** Flashes, Vulnerable, Suppress, and Concuss historically grant assists, but no source fetched here confirmed the exact window [U]. Treat `assistants[]` as a black box that blends damage, debuff, and heal assists.
- **Metrics [D]:**
  - **APR** (assists per round).
  - **Assist share** = team assists / team kills, and **Assisted-kill %** = kills with ≥1 assistant / kills. The latter is the best simple "kills were set up by teammates" proxy.
  - **Assist network graph:** edges assistant→killer, weighted by count. This reveals duos (e.g. initiator→duelist).
  - **Casts per round by role** = `abilityCasts.* / roundsPlayed`, using a match-level aggregate only. Map `characterId` to role via valorant-api.com agents endpoint [U].
  - **Ability-kill share** = kills with `finishingDamage.damageType == "Ability"` / kills.
- **Pitfalls:**
  - Patch 13.08 changed assist logic, so mark a patch boundary on time-series charts [V/D].
  - Per-round utility timing is unavailable from the Riot public API, so you can't do "flash → kill within 2 s" without demo or replay data [U].
  - The VCT 2022 agent-comparison post excluded older years partly because assist calculations had changed [V].
- **Role benchmarks:** Not found as numbers. KAST role ranges (§2.2) are the best available proxy [U].

### 2.8 Spatial coordination (from `playerLocations` snapshots)

All metrics below are design proposals [D] built from fields verified in §1. Compute them at every kill event (and at plant/defuse), restricted to alive players of a team.
- **Team centroid & spread:** centroid c = mean(x, y). **Spread** = mean ‖p_i − c‖, or the max pairwise distance.
- **Convex hull area** (`scipy.spatial.ConvexHull`, needs ≥3 alive players). This measures "how much map we cover".
- **Nearest-teammate distance (NTD)** for the victim at death time. A large NTD means the death was untradeable, which links directly to §2.1. Bucket NTD against the traded-death rate to empirically find "tradeable spacing" per map.
- **Site stacking:** Count players within radius R of each site centroid. Plant/site centroids can come from historical `plantLocation` clusters.
- **Rotations:** Change in nearest-site assignment of players between consecutive snapshots. This is coarse because snapshots are irregular.
- **Crossfire proxy:** For a kill, check whether ≥2 teammates of the killer had `viewRadians` pointing within ±θ of the victim's location from distinct angles (angle between sight lines > 30°). Experimental [D/U].
- **Pitfalls:**
  - Euclidean distance ignores walls. Xenopoulos et al. argue for nav-mesh graph distance in CS because walls block movement and the map is 3D [V]. VALORANT has no public nav mesh, so this is a limitation to state on the dashboard [U].
  - Units are game units, and minimap projection needs per-map transforms [U].
  - Snapshots are biased toward fight moments.
  - Dota 2 research found *higher* movement synchrony was associated with *worse* team ranking [V]. "Tighter" does not automatically mean "better coordinated", so present spread as descriptive, not normative.

### 2.9 Other team-level signals [D]

- **Party/premade effect:** Compare trade% and assisted-kill% for players sharing `partyId` vs not.
- **Kill clustering:** Number of "fights" per round (kills separated by > W s start a new fight) and kills per fight. Coordinated executes produce short, dense fights.
- **Round win probability added (WPA)** per player, using a simple model on (alive counts, plant, time, loadout). In CS, a WPA-style stat had the highest correlation with round win% (r = 0.98) in the Nomiun analysis [V].

---

## 3. Academic summary

| Paper | Authors, year, venue | Relevance |
|---|---|---|
| **Valuing Player Actions in Counter-Strike: Global Offensive** (arXiv:2011.01324) | P. Xenopoulos, H. Doraiswamy, C. Silva, 2020 (IEEE BigData 2020 [U on venue]) | Values each action by the change in win probability. Uses an XGBoost WP model with equipment value, HP remaining, players remaining, bomb state, and team-to-bombsite distance. Equipment and HP ranked above players-remaining in feature importance. Introduces nav-mesh **graph distance** (A*) as a better measure than Euclidean. Built on 70M+ events. [V] |
| **ggViz: Accelerating Large-Scale Esports Game Analysis** (arXiv:2107.06495) | P. Xenopoulos, J. Rulff, C. Silva, 2021/22 (CHI PLAY / PACMHCI, DOI 10.1145/3549501 [U]) | Visual-analytics system for querying CS:GO game states and spatial situations, built with input from coaches/analysts. A design reference for spatial replay and query UI. [V title/link, details U] |
| **Analyzing the Differences between Professional and Amateur Esports through Win Probability** | P. Xenopoulos, W. R. Freeman, C. Silva, WWW '22 (ACM Web Conf), pp. 3418–3427, DOI 10.1145/3485447.3512277 | Compares pro and amateur CS via WP models. Relevant to "don't compare ranked players to pro benchmarks". [V metadata; findings not fetched] |
| **ESTA: An Esports Trajectory and Action Dataset** (arXiv:2209.09861) | P. Xenopoulos, C. Silva, 2022 | 1,558 pro CS games, about 8.6M actions, 417k trajectories, and the **awpy** parser. awpy's KAST/trade code is a ready reference implementation (3 s KAST window). [V] |
| **Round Outcome Prediction in VALORANT Using Tactical Features from Video Analysis** (arXiv:2510.17199) | N. Hayakawa, K. Shimari, K. Yamasaki, H. Hoshikawa, R. Tsuchida, K. Matsumoto, 2025 | TimeSformer on minimap video plus tactical event labels gave about 81% round-outcome accuracy, with the largest gains mid-round onward. This is the closest VALORANT-specific spatial/coordination work. [V] |
| **Implicit coordination dynamics: a synchrony-based study on team positioning and performance in competitive Dota 2** | U. Habaraduwa, P. Mavromoustakos Blom, T. Wiltshire, 2024, IEEE Transactions on Games | Cluster-phase synchrony of player movement. Higher synchrony was associated with *lower* team rank, which suggests a balance of specialization and collective action. A cautionary result for spread/cohesion metrics. [V] |
| **What makes a strong team? Using collective intelligence to predict team performance in League of Legends** | Y. J. Kim, D. Engel, A. W. Woolley, J. Lin, N. McArthur, T. W. Malone, CSCW 2017 | Collective intelligence predicts team performance in LoL. [V metadata; findings summarized from title only] |
| **Collective Intelligence Outperforms Individual Talent: A Case Study in League of Legends** (arXiv:2506.02706) | A. J. Caldeira, S. Maharjan, S. Majumdar, E. Pournaras, 2025 | Uses graph/topological measures of cooperative interaction. Coordinated teams outperformed individually skilled ones. Supports assist-network graphs. [V] |
| **Voice Communication Analysis in Esports** (arXiv:2411.19793) | A. Vinot, N. Perez, 2024 | LLM/NLP analysis of LoL team comms. Effective voice comms is linked to performance. Comms data is not in Riot JSON, so this is out of scope for us. [V] |

Takeaways for the backend [D]:
1. Win-probability-delta (WPA) is the academic standard for crediting actions, including coordination actions such as trades and assists.
2. Spatial distance should ideally be path-based. With x,y-only snapshots we must document the limitation.
3. Coordination is not monotonic in cohesion (Dota 2 result).

---

## 4. Expert / analyst takeaways

- **Trading is the core coordination skill.** Coaching content stresses staying close behind the entry so the enemy can't escape after winning the first duel. The exception is when the enemy doesn't expect a follow-up, in which case a delayed refrag may be better (Mobalytics/ValorantPro). Agents with escapes (Jett, Reyna, Yoru) can entry without needing to be traded [V].
- **Spacing has a sweet spot.** Players too far apart can't trade, and players too close can lose both to one grenade (csdb.gg, CS) [V]. This supports a nearest-teammate-distance metric with a "band", not a "smaller is better" metric.
- **What actually predicts winning (CS, Nomiun analysis across Big Event teams):**
  - Correlation with team round win%: Kill-diff/round 0.97, Rating 0.97, ADR 0.95, 4v5 conversion 0.94, "rounds with a kill" 0.93, KAST 0.90, 5v4 conversion 0.88, opening kills/round 0.87, Traded Death% 0.67 [V].
  - Implication: show trade% as a *diagnostic* (why you lose fights), not as a headline KPI [D].
- **Community skepticism of KAST:** VLR users note it rewards surviving and that rating systems skew toward low deaths [V].
- **Official/broadcast stats:** Riot's VCT Data Drop highlights team post-plant win% and defuse rates [V]. THESPIKE features FB, FBSR, and clutch rate [V]. VLR shows ACS, K/D, KAST, ADR, HS%, FK, FD. Industry precedent (OP.GG replay) groups "teamplay" as deaths traded, kills traded back, trade conversion, and bait rate [V].
- **Data access:** The 2021 Upcomer piece notes that analysts needed rib.gg server-side access because the Riot API doesn't expose things like utility assists [V, possibly outdated]. rib.gg is still active as of Nov 2026, but its trade-window definition was not found [V/U].

---

## 5. Suggested dashboard panel set [D]

1. **Trade panel:** traded-death %, refrag count, untraded deaths list (clickable to minimap), and a window toggle (3 s/5 s).
2. **KAST breakdown:** a stacked bar of K/A/S/T contributions per player, with role reference bands.
3. **Opening duels:** FK/FD/differential, FB success rate, team round win% after FK vs after FD, split by side.
4. **Advantage state heatmap:** an n-vs-m matrix of round win%, plus 5v4 and 4v5 conversion.
5. **Clutch table:** attempts and wins by 1vX, with Wilson CIs.
6. **Post-plant/retake:** win% by man-count at plant, and position snapshot at plant.
7. **Utility/assists:** assisted-kill %, an assist network graph, and casts/round by role. Add a patch-13.08 caveat badge.
8. **Spatial:** spread/hull area at each kill, and an NTD-vs-traded% curve per map.

---

## 6. Sources

Definitions / stats sites
- THESPIKE KAST intro (5 s window): https://www.thespike.gg/forums/topic/9703/introducing-kast-metric
- esports.net KAST guide (benchmarks, 3–4 s): https://www.esports.net/wiki/guides/what-is-kast-valorant/
- awpy KAST/trade source code: https://awpy.readthedocs.io/en/latest/_modules/awpy/stats/kast.html
- csdb.gg glossary (trade, KAST, spacing): https://csdb.gg/glossary/
- VLR rating-system thread: https://www.vlr.gg/post/5224471/about-the-vlr-rating-system
- VLR "comparing valorant agents in 2022": https://vlr.gg/post/1020709
- OP.GG VALORANT replay analysis (teamplay metrics): https://op.gg/valorant/replay
- rib.gg homepage: https://www.rib.gg/
- Red Bull VALORANT stats guide: https://www.redbull.com/us-en/valorant-stats-guide

Benchmarks
- Upcomer, Masters Berlin questions (71.39% FB round win): https://upcomer.com/answering-valorant-masters-berlin-questions-part-1
- THESPIKE first-blood fraggers, Masters Santiago: https://www.thespike.gg/valorant/news/best-first-blood-fraggers-at-vct-masters-santiago/7779
- THESPIKE clutch kings 2026: https://www.thespike.gg/valorant/news/clutch-kings-of-2026-the-coldest-operatives-heading-into-valorant-champions/8898
- Riot VALORANT Data Drop VCT 2023: https://playvalorant.com/en-us/news/dev/valorant-data-drop-vct-2023
- Abios VALORANT data (map side win rates): https://abiosgaming.com/press/valorant-data-statistics/
- Nomiun, "How good are the stats we use" (CS correlations): https://nomiun.substack.com/p/how-good-are-the-stats-we-use

Riot API / assists
- val-match-v1 DTO mirror: https://glama.ai/mcp/servers/@chirpon9/riot-docs-mcp/blob/bd23bbcbe155efed4c6774a7dde0bb8020d76191/src/riot_docs/val-match-v1.md
- Dexerto, patch 13.10 assist changes: https://www.dexerto.com/valorant/valorant-13-10-update-bring-sentinel-buffs-and-big-changes-to-assists-3426986/

Coaching
- Mobalytics/ValorantPro "how to trade": https://mobalytics.gg/blog/valorant-how-to-trade/

Academic
- Valuing Player Actions in CS:GO: https://arxiv.org/abs/2011.01324
- ggViz: https://arxiv.org/abs/2107.06495
- Pro vs Amateur via Win Probability (WWW'22): https://doi.org/10.1145/3485447.3512277 (https://ir.webis.de/anthology/2022.wwwconf_conference-2022.332)
- ESTA dataset: https://arxiv.org/abs/2209.09861
- VALORANT round outcome prediction (2025): https://arxiv.org/abs/2510.17199
- Dota 2 implicit coordination (IEEE ToG 2024): https://research.tilburguniversity.edu/en/publications/implicit-coordination-dynamics-a-synchrony-based-study-on-team-po-2/
- Kim et al. CSCW 2017: https://muriteams.cs.ucsb.edu/node/878
- Collective Intelligence in LoL (2025): https://arxiv.org/abs/2506.02706
- Voice Communication Analysis in Esports (2024): https://arxiv.org/abs/2411.19793

### Gaps / not found
- The VLR.gg, rib.gg, and HLTV trade-window lengths are not published in any source reached.
- No published league-average VALORANT values for traded-death %, 5v4 conversion, post-plant win %, or retake win %.
- The exact debuff-assist (flash/vulnerable) window under current rules is unconfirmed.
- Whether `ability.*Effects` is populated in current Riot match JSON is unconfirmed, so test with real data.
- Findings sections of Kim et al. 2017 and WWW'22 were not fetched (metadata only).
