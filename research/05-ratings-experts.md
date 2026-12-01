# 05 — Existing Rating Systems, Pro Analytics Tools, and Expert Frameworks

Research date: 2026-11-30. Scope: inform a Python/Pandas VALORANT match-performance dashboard tracking **accuracy, reaction time (speed), and team coordination**. Research only, nothing built.

Confidence markers: **[V]** verified from a primary or near-primary source fetched in this session; **[S]** secondary source (news/guide site); **[U]** uncertain / not confirmed / from recollection, verify before relying on it.

---

## 1. Composite rating formulas

### 1.1 VALORANT in-game ACS (Average Combat Score), legacy
Source: esports.net ACS guide [S]; Dignitas article [S] agrees on assist value and last-kill value.

| Component | Points |
|---|---|
| Damage | 1 pt per damage dealt |
| Kill, by enemies alive at time of kill | 150 (5 alive), 130 (4), 110 (3), 90 (2), 70 (last enemy) |
| Multi-kill bonus in a round | +50 (2K), +100 (3K), +150 (4K) [S; 5K bonus not stated, likely +200 **[U]**] |
| Non-damaging assist | 25 |
| ACS | sum / rounds played |

Note: Riot never published this officially; the numbers are community-derived **[U-ish]**. Pandas-friendly: compute per-round then average.

**Critiques (why ACS overrates duelists/baiters):**
- Same formula for every role; damage and kills dominate, a non-damaging assist is worth 25 vs 70+ for a kill (Dignitas) [S].
- Utility effects that block sightlines, displace, or deny space are not captured at all; Riot's API does not even record them (Dignitas) [S].
- In 2022 pro data all six duelists ranked top-6 in ACS by agent, with a big drop to other roles; ACS must be read relative to role (VLR agent comparison post) [S].
- ACS credits multi-kills equally whether or not they change the round, e.g., kills on a retake that was already won or "exit" kills (Medium impact-value article) [S].
- Benchmarks: pro ACS mean ~196 (rib.gg data, May 2022), 250+ rare; pro KPR mean ~0.67 (Dignitas) [S].

### 1.2 VALORANT Performance Score (new, replaces ACS) [V]
- Introduced in **Patch 13.06 (Oct 2026)**; 0–500 scale; shown in Competitive/Unrated/Swiftplay/Premier; decides match MVP; **no effect on RR** (Riot support page, prosettings) [V].
- Inputs (per-round, ordered by weight on Riot's page): damage; **adjusted kills and adjusted deaths** weighted by "contextual value" (e.g., first blood worth more than a late kill; an entry death that opens a site is treated differently); trades (securing and being traded; window undisclosed); assists; **utility usage normalized per agent and per ability**; spike plants/defuses [V].
- Formula and weights not public [V].
- Takeaway for us: Riot itself moved toward context-weighted kills + trades + per-agent normalized utility, which is the direction this dashboard should follow.

### 1.3 VLR.gg Rating 1.0 and 2.0 [V for 2.0 article]
- Rating 1.0 inputs: kill, death, assist, damage, and **survival** contributions; kills/deaths weighted by economy advantage, trading, and per-fight player differential; calibrated on mid-2021 to mid-2022 data.
- **Rating 2.0 (announced 2024-08-22):**
  - Removes the survival component (to stop rewarding passive play).
  - Fight weighting by players alive was rebalanced: turning a 4v5 into a 5v5-equivalent is valued about the same as turning an even fight into a man advantage (1.0 undervalued equalizing).
  - Reduced effect of trading; reduced assist weight (patch 5.12 had inflated KAY/O, controller, and some initiator assists).
  - Normalized to **mean 1.0, SD 1/3**.
  - No role adjustments. Exact weights **not published**.
- Community critique: rating favors players who survive and get trades; may underrate entry/space-taking (VLR forum thread) [S].

### 1.4 THESPIKE.gg Rating [V – inputs only]
Exact formula withheld by THESPIKE. Inputs: K/D/A; opening duels (FK/FD); multi-kills 2–6; clutches 1v1–1v6; plants and defuses weighted by round scenario; each team's economy at round start. Applied to games from 2021 on.

### 1.5 rib.gg [V – status]
rib.gg (pro-level VALORANT data used by coaches, analysts, casters, scouts) **shut down from December 1, 2024**; it said it could not build a strategic relationship with Riot (Spike Drop newsletter). Its rating formula is not documented in sources found **[U]**. Historical benchmarks quoted from rib.gg data (Dignitas) still useful.

### 1.6 Tracker.gg "Tracker Score" [V]
Introduced Feb 2023; 0–1000 relative to the player population; tiers S/A/B/C/D. VALORANT inputs: **Win %, KAST, ACS, Damage Delta per Round** (weighted; weights not published). No agent/role adjustment described.

### 1.7 HLTV (CS) ratings, the template most VALORANT ratings copy
**Rating 1.0 [U]:** KPR, survival, multi-kill rounds vs. averages (from recollection).

**Rating 2.0 (2017), community reverse-engineered [V via awpy source code]:**
```
Impact  = 2.13*KPR + 0.42*APR - 0.41
Rating  = 0.0073*KAST + 0.3591*KPR - 0.5329*DPR + 0.2372*Impact + 0.0032*ADR + 0.1587
```
(KAST in percent units, e.g. 72; ADR in damage. This is an approximation fit by a fan, not HLTV's official formula.) Rating 2.1 was an incremental CS2 recalibration **[U, details not fetched]**.

**Rating 3.0 (live 2025-08-20 on CS2 matches; updated ~Oct 2025 with retroactive recalculation) [S, dust2.us]:**
- Sub-ratings: Kills, Damage, Survival, KAST, Multi-Kills, **Round Swing**. "Impact" removed (replaced by Round Swing + Multi-Kill).
- **Round Swing:** change in team win probability before vs. after each kill, conditioned on map, side, and economy. Credit split using final-damage, damage share, flash assists, and whether the kill was a trade.
- **Eco adjustment:** six equipment classes (sniper, tier-1 rifles, tier-2 rifles, SMG/shotgun, upgraded pistol, starter pistol). Kill/Damage/Survival adjusted using duel win rate for map/side/equipment; KAST and Multi-Kill adjusted using action probability given map, side, own equipment, and opposing average equipment. HLTV: only 44.7% of duels are between same-econ players.
- Trade denials (two kills within 5 s) and failed trades (both die within 5 s: second penalized, first rewarded) added; assist threshold reset to 40 damage.
- Weights not published.

### 1.8 Win-probability / round-swing models
- **Xenopoulos et al., "Valuing Player Actions in CS:GO" (arXiv 2011.01324) [V]:** XGBoost win-probability model on ~55M training game states (4,682 LAN matches); features include map, time, equipment value, players/HP remaining, bomb status, distance to sites. Player value = WPA (win probability added) of damage events; victim charged the negative. WPA was the most month-to-month stable metric (r=0.40), less collinear with KDR (0.73) than HLTV 2.0 (0.93). Equipment value was the top feature, then HP. Bootstrap rounds to get uncertainty. Does **not** adjust for team strength.
- **"Round Outcome Prediction in VALORANT" (arXiv 2510.17199) [V]:** TimeSformer on 2024 broadcast minimaps (21,229 rounds). Adding tactical events (footstep-inferred enemy presence, skill usage) raised accuracy from 72.3% to 80.6% overall and ~90% mid/late round. Information gained/denied was the strongest predictor. Preliminary (100-round eval).
- **Medium "Valorant impact value" [S]:** per-event win-probability deltas; example where a Sage with worst KDA (11/14) ranked 2nd on impact because his kills were decisive.
- **DeMars DeRover (NRG), MIT Sloan "Winning duels in VALORANT" [V abstract]:** ML model of duel difficulty from positioning gives each side a duel win probability; actual minus expected identifies over/under-performers. Code on GitHub (not inspected).
- **Baseline state values (VCT 2022 reference book) [S]:** 5v4 rounds won 69%, 4v5 28%, 1v1 49%; eco rounds won 6%, anti-eco 91%; pistol ~50%. Useful as a lookup-table WP model if we cannot train one.

---

## 2. Commercial and pro tools

| Tool | Audience | Key metrics | Visualizations / features | Rating | Notes |
|---|---|---|---|---|---|
| **VLR.gg** | Pro scene | Rating 2.0, ACS, K/D/A, KAST, ADR, HS%, FK/FD, clutches | Match pages, player/agent tables | VLR Rating 2.0 (mean 1, SD 1/3) | Free; scraped by community tools [V] |
| **THESPIKE.gg** | Pro scene | Rating, ADR, KAST, clutch %, agent pick rate | Stats hub, player pages | THESPIKE rating (closed formula) [V] |
| **rib.gg** | Pro analysts, casters | Deep round-level pro data | Was used for post-match threads | Unknown | **Closed Dec 2024** [V] |
| **Tracker.gg** | Ranked players | Win %, KAST, KDA, score/round, FB, aces, HS%, DDΔ | Profiles by act, Overwolf overlay, mobile app | Tracker Score 0–1000 [V] |
| **OP.GG Replay Analysis (beta)** | Ranked players | **Reaction time (ms), aim settle time**, pre-aim angle, facing-at-onset, head-level aim %, **first-bullet accuracy**, hit rate, HS%, counter-strafe rate, still-shot share, deaths traded, kills traded back, trade conversion, **baiting**, ADR, opening duel WR, clutch WR | Six-category "power graph" + letter grade, spray/recoil analysis, movement heatmaps by side, round flow, ability utilization, 2D replay of all 10 players, coaching prescription | Letter grade | Requires replay upload, Patch 13.00+ [V]. **Closest existing product to this dashboard's scope.** |
| **Blitz.gg** | Ranked | HS%, WR, KDA, combat score; map/agent/weapon DB | In-game overlay, AI post-game analysis | none documented | [S] |
| **Mobalytics** | Ranked | Profiles, leaderboards, lineups, activity calendar | Calendar of best/worst days | GPI is **LoL-only** per its own page [V]; no VALORANT GPI found |
| **Leetify (CS2 reference)** | CS players | Time to Damage, crosshair placement (deg), counter-strafing %, spray accuracy, head accuracy, trade attempts/successes, flash efficiency, unused utility on death | Per-stat percentile bars | Leetify Rating = win-rate impact [V] | Best-documented aim metric definitions; no VALORANT support confirmed **[U]** |
| **Riot in-client** | All | Performance Score + factor breakdown, bell curve vs others | Performance tab, Head-to-Head, Timeline | Performance Score 0–500 [V] |
| **GRID / VALORANT Data Portal (VDP)** | VCT partner teams | Official match + scrim in-game data | Automated portal | n/a | Launched Feb 2023, partner teams only [V]. GRID is Riot's exclusive esports data partner (Dec 2023) [S]. |
| **Riot Games Open Access (GRID)** | Students, researchers, hobbyists | Central Data Feed, Series State API (incl. Loopfeed) for VCT | API | n/a | Free, self-serve API key, non-commercial, 5-min delay on live data [V]. **Most realistic official pro-data source for this project.** |
| Bayes Esports, Shot Caller | — | — | — | — | Not found in this session's sources; Bayes historically supplied esports data feeds, and Shot Caller is a LoL tool **[U]**; do not rely on them |

What pro analysts actually use [S, Upcomer]: VOD review for anti-stratting and opponent tendencies is the core; spreadsheets of patterns are a minor part. Fnatic's head coach said an analyst who only supplies stats would add little. NRG has done in-house ML duel modeling (Sloan paper). The VDP is the official data feed.

---

## 3. Role-specific expectations

| Role | Primary job | Stats that should look good | Stats expected to look worse | Pro KAST range [S, esports.net] | ACS range [S, ranked-level guide, low confidence] |
|---|---|---|---|---|---|
| **Duelist** | Create space, take opening duels | FKPR, KPR, ADR, multi-kills, trade-adjusted FD (entry deaths that get traded are fine) | DPR, FDPR, KAST | 55–65% | 165–215 |
| **Initiator** | Gather info, enable entries with flashes/recon | Assists/round, flash/stun assists, KAST, kills off own utility | FK share | 58–67% | 155–205 |
| **Controller** | Smokes, site exec/retake, post-plant | Survival, KAST, assists (smokes generate assists), post-plant win %, low DPR | KPR, ACS, FK | 69–74% | 150–200 |
| **Sentinel** | Anchor, flank watch, retake info | Survival, KAST, clutch %, holds/defensive first kills, rating 2.0 | KPR on attack, ADR | 68–73% | 140–190 |

Supporting evidence:
- 2022 pro agent data: duelists have higher KPR and DPR; controllers die least (post-plant utility); KAST tracks DPR more than KPR; Jett/Chamber are positive in opening duels, most others negative; KAY/O and controllers lead assists; Breach near bottom of K/D because his value goes to teammates (VLR post) [S].
- Community proposal: evaluate Sentinels by rating, Initiators by KAST, Duelists by ACS + first bloods (VLR thread) [S].
- IGLs: expect lower ADR due to space-control/enabling responsibilities (THESPIKE 2025 MVP article) [S].
- Agent-specific: Riot normalizes utility per agent and per ability in Performance Score, because raw ability counts are not comparable (e.g., Chamber, Clove) [V].
- Riot's VCT 2023 Data Drop measured agent K/D (min 5 games), ultimate impact (only for status/damage ults; Astra/Viper ults excluded as hard to measure), and flash duration (full flash 1–3.1 s; min 20 enemy flashes hit) [V].

---

## 4. Expert takeaways (paraphrased)

1. **No single stat is enough; read stats through role.** Consistent theme across VLR threads, THESPIKE, Dignitas, and the CS2 editorial.
2. **Context beats counts.** A kill's value depends on round state (players alive, economy, time, spike). HLTV 3.0, VLR 2.0, and Riot's Performance Score all moved this way.
3. **Utility and information are the largest blind spot.** Smokes, displacement, blocked sightlines are not in Riot's API (Dignitas); the VALORANT round-prediction paper found information gained/denied is the strongest round-outcome predictor.
4. **Entry deaths are not all bad.** An entry death that is traded or opens a site should not be scored like a random death (Riot Performance Score; CS2 editorial; VLR thread).
5. **Baiting and saving inflate stats.** Players who bait teammates or farm opening kills while saving can look good (VLR thread); OP.GG now measures "baiting" explicitly.
6. **Trading is the core coordination signal.** KAST includes "traded"; HLTV 3.0 added trade denials and failed trades; OP.GG reports deaths traded, kills traded back, trade conversion; Leetify reports trade attempts vs successes.
7. **Analysts care about VOD and tendencies more than ratings** (Upcomer, Fnatic coach). A dashboard should link numbers back to rounds/timestamps.
8. **Expected-vs-actual framing** (NRG Sloan paper; Xenopoulos WPA) is how pro-level models separate skill from situation.
9. **Stability matters.** Win-probability-added was the most month-to-month stable player metric in CS (Xenopoulos).

---

## 5. Pitfalls checklist

- [ ] **Small samples.** Riot's own Data Drop used minimums (5 games per agent, 20 pistol rounds, 20 flashes hit, 5 casts per ult). THESPIKE flagged a 425-round player as unreliable vs ~2,000-round peers. Show sample size and confidence intervals (bootstrap rounds, as in Xenopoulos) on every metric; grey out below thresholds.
- [ ] **Eco / anti-eco.** Eco rounds won ~6%, anti-eco ~91% (VCT 2022). Only 44.7% of CS duels are same-economy (HLTV). Tag each round's buy type for both teams and either filter or weight kills by equipment matchup.
- [ ] **Stat padding / exit frags / garbage time.** Kills after the round is decided (post-round-win saves, kills on a lost retake) inflate ACS/KPR. Weight by win-probability delta; flag kills where |ΔWP| is near zero.
- [ ] **Baiting.** High K/D with low "traded-death" share for teammates can signal baiting. Measure who entered and who traded.
- [ ] **Entry deaths.** Separate traded vs untraded first deaths; do not penalize traded entries equally.
- [ ] **Map and side effects.** Many maps are attack- or defense-sided; HLTV 3.0 conditions on map + side. Normalize per map-side.
- [ ] **Opponent strength.** Not handled by VLR, THESPIKE, or Xenopoulos; suggested fixes are Elo/team rankings or betting lines. Cross-team comparisons of tournament totals are unreliable (VLR thread).
- [ ] **Momentum confounds.** Apparent round-streak momentum is largely economy and team strength (VLR momentum thread).
- [ ] **Role/agent mismatch.** Compare within role/agent or use percentiles per role.
- [ ] **Assist inflation by patch.** VLR cut assist weight after patch 5.12 inflated KAY/O/controller assists; recalibrate when patches change.
- [ ] **Reaction-time proxies are mixtures.** Leetify warns Time to Damage is not pure reaction time (also accuracy, crosshair placement, fire rate). Label metrics honestly.
- [ ] **Data access.** Riot API lacks utility-effect data; rib.gg died partly over Riot relations; Riot Open Access via GRID is non-commercial.

---

## 6. Recommended composite: Accuracy / Speed / Coordination

Design principles drawn from sources: (a) per-round rates, not totals; (b) context-weight via win probability where possible (HLTV 3.0, Riot PS, WPA); (c) normalize within role/agent and map-side (Riot per-agent normalization, HLTV map/side conditioning); (d) express each sub-score as a percentile or z-score vs. a reference population, scaled like VLR (mean 1.0, SD 1/3) or 0–100; (e) show n and uncertainty.

### 6.1 Accuracy (mechanical precision)
Inputs (what's available depends on data source; OP.GG and Leetify define these):
- First-bullet accuracy, head-level aim % / head accuracy, overall hit rate, HS% (body-shot-adjusted).
- Crosshair placement (degrees moved from first sight to first hit, median; lower better) — Leetify definition.
- Counter-strafe / still-shot share — OP.GG, Leetify.
- Optional outcome anchor: eco-adjusted duel win rate (HLTV 3.0 style: duels won vs expected given equipment).

Suggested weighting **[design proposal, not sourced]**: 35% first-bullet/head-level accuracy, 25% crosshair placement, 20% eco-adjusted duel win %, 20% movement discipline. Normalize per weapon class (rifle vs sniper vs pistol), per HLTV's equipment classes.

### 6.2 Speed (reaction and tempo)
- Reaction time (ms) and aim settle time — OP.GG definitions; or **Time to Damage** (median s from first sight to first damage, drop values ≥1 s) — Leetify definition. Label as "time to damage," not pure reaction.
- Opening-duel win rate and FKPR (role-normalized; duelists expected high).
- Trade speed: median seconds from teammate death to the trade kill (within a 3–5 s window; KAST uses ~3–4 s, HLTV 3.0 uses 5 s).

Suggested weighting **[proposal]**: 40% time-to-damage/reaction, 30% opening duel win % (role-relative), 30% trade speed.

### 6.3 Coordination (team play)
- **Trade metrics:** % of own deaths traded, trade conversion (kills that avenge a teammate within window), trade attempts vs successes (Leetify), failed trades and trade denials (HLTV 3.0).
- **KAST** (role-normalized: duelist 55–65%, controller 69–74%).
- **Utility-to-kill linkage:** flash/stun/recon assists, enemies flashed per flash, kills on blinded/revealed enemies within N seconds of a teammate's utility, unused utility on death (Leetify). Normalize per agent (Riot).
- **Baiting index:** share of the player's kills that came within the trade window after a teammate died while the player was not first contact (OP.GG concept).
- **Spacing / post-plant**: post-plant win rate, plant/defuse involvement (THESPIKE, Riot PS).

Suggested weighting **[proposal]**: 35% trade participation (traded deaths + trade kills), 25% KAST, 25% utility-enabled kills/assists, 15% post-plant / objective, minus baiting penalty.

### 6.4 Optional impact layer
A **Round Swing** column: Δ win probability per kill/death using a simple lookup model (players alive × economy class × spike state × side), seeded from VCT baselines (5v4 69%, 4v5 28%, etc.) or a logistic/XGBoost model if round-level data exists. Use it to (a) down-weight garbage-time kills inside Accuracy/Speed outcome stats and (b) show an impact score alongside the three pillars. Split credit by damage share and utility assist, per HLTV 3.0.

### 6.5 Presentation
- Radar or bar "power graph" of the three pillars (OP.GG uses six categories + letter grade).
- Role badges with role-relative percentiles; bell curve vs reference (Riot Performance tab).
- Per-round timeline linking each metric back to the round (analysts prioritize VOD/round context).
- Sample-size and CI indicators on every number.

---

## 7. Sources

Ratings
- VLR Rating 2.0 update: https://www.vlr.gg/post/4025796/vlr-rating-2-0-update
- VLR forum, "What stat metric is the best?": https://www.vlr.gg/post/3320607/what-stat-metric-is-the-best
- VLR forum, "Stats in Valorant": https://vlr.gg/post/4373853/stats-in-valorant
- THESPIKE ratings (website update 1.05): https://www.thespike.gg/news/player-ratings-matches-results-notifications-vods-pages-and-more-website-update-1-05/733
- Tracker Score: https://tracker.gg/articles/tracker-score-our-new-performance-rating
- Riot Performance Score (support): https://support.riotgames.com/valorant/gameplay/performance-score
- Prosettings, Performance Score explained: https://prosettings.net/blog/valorant-performance-score-accolades-and-new-stats-explained/
- ACS formula (esports.net): https://www.esports.net/wiki/guides/acs-explained-valorant/
- KAST (esports.net): https://www.esports.net/wiki/guides/what-is-kast-valorant/
- HLTV Rating 3.0 launch (dust2.us): https://www.dust2.us/news/64901/hltv-launches-rating-30
- HLTV Rating 3.0 update (dust2.us): https://dust2.us/news/67183/hltv-releases-update-for-rating-30
- HLTV 2.0 reverse-engineered coefficients (awpy): https://awpy.readthedocs.io/en/latest/_modules/awpy/stats/rating.html

Win probability / research
- Xenopoulos et al., Valuing Player Actions in CS:GO: https://arxiv.org/pdf/2011.01324
- Round Outcome Prediction in VALORANT: https://arxiv.org/html/2510.17199v1
- DeRover, Winning duels in VALORANT (MIT Sloan): https://sloansportsconference.com/research-papers/winning-duels-in-valorant-a-visualization-of-optimal-positioning
- Valorant impact value (Medium): https://medium.com/@matbessa12/valorant-impact-value-giving-credit-where-credit-is-due-d2b4ca66f03d
- Unofficial VCT 2022 Reference Book: https://jydnvisuals.github.io/valreference/UNOFFICIALVCT2022REFERENCEBOOK.pdf
- Momentum in VALORANT (VLR): https://vlr.gg/post/4659774/momentum-in-valorant-update
- Riot, VALORANT Data Drop VCT 2023: https://playvalorant.com/en-us/news/dev/valorant-data-drop-vct-2023

Tools / data
- OP.GG VALORANT Replay Analysis: https://op.gg/valorant/replay
- Best Valorant stat trackers (whatifgaming): https://whatifgaming.com/best-valorant-stat-trackers/
- Mobalytics GPI: https://mobalytics.gg/gpi/
- Leetify stats glossary: https://leetify.com/blog/leetify-stats-glossary
- Riot + GRID VALORANT Data Portal: https://valorantesports.com/news/riot-games-and-grid-launch-new-valorant-data-portal/
- Riot + GRID exclusive partnership: https://grid.gg/riot-games-and-grid-announce-exclusive-global-esports-data-partnership/
- Riot Open Access via GRID (Inven Global): https://www.invenglobal.com/articles/28744/riot-games-and-grid-open-official-lol-and-valorant-esports-data-to-the-community-for-free
- rib.gg shutdown (Spike Drop): https://spikedrop.beehiiv.com/p/ep-4-rip-to-rib-sen-city-classic-preview

Expert frameworks
- Dignitas, Value in Valorant: https://dignitas.gg/articles/value-in-valorant-the-absence-of-information
- Dignitas, Determining the best pros with analytics: https://dignitas.gg/articles/determining-the-best-valorant-professionals-by-using-the-power-of-analytics
- VLR, Comparing Valorant agents in 2022: https://www.vlr.gg/post/1025837/comparing-valorant-agents-in-2022
- THESPIKE, 2025 MVP performances: https://www.thespike.gg/valorant/news/the-numbers-behind-the-best-analyzing-valorant-s-2025-mvp-performances/7435
- Upcomer, role of an analyst in VALORANT: https://upcomer.com/brainiacs-unite-understanding-the-role-of-an-analyst-in-valorant/
- TalkEsport, myth of CS2 stats: https://www.talkesport.com/editorials/exposing-the-myth-of-cs2-stats-why-ratings-dont-reflect-true-skill/

Not retrieved (failed fetch or not found): HLTV's own "Introducing Rating 3.0" article; escorenews 3.0 explainer; esportsinsider GRID VCT 2025 data piece; TalkEsport interview with Bleed's analyst on impact rating; any public rib.gg rating formula; Bayes Esports and Shot Caller VALORANT details.
