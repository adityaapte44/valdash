# 03 — Reaction Time & Mechanical Speed: How to Measure or Proxy It

Research date: 2026-11-30. Scope: research only, nothing built. Target stack: Python + Pandas.

**Bottom line:** Riot match data has no reaction-time (RT) field, and nothing derivable from it isolates RT. Kill events carry millisecond timestamps and positions. Damage events have no timestamps. Peeker's advantage (about 71–141 ms) and weapon time-to-kill (TTK, about 0–750 ms) are both as large as or larger than the RT differences between players. The defensible approach has two parts:
1. **Measure RT directly outside the game** with a browser PVT or simple-RT task, or by importing aim-trainer data.
2. **Label in-game timing metrics as "engagement speed" proxies, not RT.** Normalize them by weapon and context, and present them as distributions.

Markers used below: **[VERIFIED]** means confirmed in a fetched source. **[UNCERTAIN]** means not confirmed, or from secondary or old sources. **[DERIVED]** means my own calculation.

---

## 1. Human reaction-time science

### 1.1 Baseline norms

| Measure | Value | Source |
|---|---|---|
| Simple visual RT, lab, online-style setup, n=1,469 (ages 18–65) | Mean 231 ms raw. About 213 ms after removing 17.8 ms of display (11.0) plus mouse (6.8) latency | Woods et al. 2015, *Front. Hum. Neurosci.* [VERIFIED] |
| Same, n=189 (ages 18–82) | Mean 238 ms raw, about 220 ms corrected | Woods et al. 2015 [VERIFIED] |
| Within-person variability | CV about 17–22% | Woods et al. 2015 [VERIFIED] |
| Human Benchmark (web, 81M+ clicks, includes hardware lag) | Median about 273 ms, mean about 284 ms | Insider Gaming, citing Human Benchmark [VERIFIED as reported, secondary] |
| Human Benchmark aim-trainer task (includes mouse movement) | Median about 400 ms | Same [VERIFIED as reported, secondary] |
| Gamer samples in latency studies (WPI "Reflex" tool, about 300 participants across 8 studies) | About 220 ms on average, roughly 50 ms faster than online population norms | Xu & Claypool (WPI), about 2025 [VERIFIED; year inferred] |
| Practical floor for visual button-press RT | About 150 ms. Auditory RT is about 30 ms faster than visual. Under 100 ms is treated as anticipation | Blur Busters; Basner & Dinges 2011 (false start below 100 ms) [VERIFIED] |
| Riot's working figure for human RT | About 300 ms, a loose engineering estimate | Riot netcode blog [VERIFIED] |

**Simple vs. choice RT.** Choice RT is slower than simple RT. Pluss et al. (2020) measured simple RT of about 290–313 ms and two-choice RT of about 318–347 ms in their setup. Absolute values depend on the apparatus, so compare within one tool only.

### 1.2 Modifiers

- **Age.** RT rises about 0.45–0.55 ms per year in adulthood, roughly 5 ms per decade (Woods 2015) [VERIFIED]. Thompson, Blair & Henrey (2014, *PLOS ONE*) analyzed 3,305 StarCraft II players aged 16–44 and found in-game cognitive-motor speed starts declining around age 24. Older players compensated with simpler strategies and more efficient use of hotkeys [VERIFIED; effect size not in the fetched summary].
- **Fatigue within a session.** Mean SRT rose from 228 ms in the first block to 237 ms in the last, about 9 ms over roughly 120 trials (Woods 2015) [VERIFIED].
- **Sleep loss.** Basner & Dinges (2011, *SLEEP*) [VERIFIED]:
  - Recommended PVT outcomes are **mean 1/RT** (response speed) and **lapse count** (RT ≥ 500 ms). They advise against mean or median RT as primary outcomes because outliers distort them.
  - 33 h awake: 1/RT effect size d about 1.93, with about 11 more lapses per 10-minute PVT.
  - Five nights of 4 h sleep: d about 1.21.
- **Caffeine.** Rogers et al. (2024, *Front. Sports Act. Living*) tested 24 FPS esports players [VERIFIED; exact ms deltas not in the abstract]:
  - 1 mg/kg and 3 mg/kg both improved PVT RT, KovaaK's static clicking score and reactive tracking accuracy versus water.
  - 3 mg/kg improved these at every time point tested (60, 80 and 100 minutes after the dose).
  - A 2021 *Cureus* RCT in 50 male gamers found 125 mg caffeine plus theacrine/methylliberine improved PVT RT [VERIFIED; no ms values in the abstract].
- **Gaming experience and training.**
  - Gamers playing more than 4 h/week were about 45 ms faster than non-gamers (Richardson et al., cited by Xu & Claypool) [VERIFIED as cited, secondary].
  - Dye, Green & Bavelier (2009, *Curr. Dir. Psychol. Sci.*) found action gamers respond faster with no loss of accuracy [VERIFIED]. The often-quoted figure of about 12% faster could not be confirmed [UNCERTAIN].
- **Elite esports players do not have faster simple RT.** Pluss et al. (2020, *J. Expertise*) compared 25 professionals, 25 recreational players and 25 controls [VERIFIED]:
  - Simple RT showed no significant difference (pros 296, recreational 290, controls 313 ms).
  - Pros were faster at two-choice RT (318 vs. 347 ms) and on precue tasks (345 vs. 392 ms).
  - The largest difference was in movement time on a Fitts task: pros 482 ms, recreational 524 ms, controls 619 ms (ηp² = .42).
  - **Implication for the dashboard:** expertise shows up more in choice and decision speed and in aim movement time than in raw simple RT.
- **Pro anecdotes, not data.** TenZ scored 138 ms on Human Benchmark on stream (Insider Gaming) [anecdote]. A Blur Busters forum user posted about 140 ms [anecdote].
- **Eye movements.** Yang et al. (2025, *Computers in Human Behavior*) compared 28 experienced FPS players with 35 non-FPS players using a 1000 Hz EyeLink [VERIFIED; no numeric values in the case study page]:
  - Experienced players made fewer fixations and saccades.
  - They more often reached the target in one saccade with no corrective fixations.
  - So efficient visual search, not raw speed, set them apart.
- **System latency matters at the ms scale.** NVIDIA (Spjut, Boudaoud & Kim, CHI 2021 workshop) ran 8 users × 400 trials per condition [VERIFIED; small n]:
  - Median aim-task completion time was 1.348 s at 12 ms system latency and 1.530 s at 20 ms.
  - The effect was significant in aggregate, d = 0.32.
  - Only 3 of the 8 users improved significantly on their own.
- **Aim-trainer learning.** Listman et al. (2021, *Front. Hum. Neurosci.*) analyzed Aim Lab Gridshot data from 7,174 players and 682k runs [VERIFIED]:
  - Accuracy plateaued in about 5 days (86% to 90%).
  - Hits per second kept rising (2.72 to 3.78 by day 60).
  - About 30 minutes of daily practice gave roughly 90% of the benefit.
  - Aim-trainer speed scores are trainable and confounded by practice, so trend them per player rather than comparing players.

---

## 2. VALORANT timing constraints

### 2.1 Netcode (Riot Technology blog, "Peeking into VALORANT's Netcode", deWet & Straily) [VERIFIED]

- Servers and clients simulate at **128 Hz**, about **7.8 ms per tick** [DERIVED]. Kill times cannot be meaningfully resolved below about 1 tick, and buffering adds several ticks.
- **Peeker's advantage** in Riot's model:
  - About 141 ms at a 35 ms ping with a 60 FPS client.
  - About 71 ms at 144 FPS.
  - The holder's effective RT budget equals the peeker's RT minus the holder's RTT and the buffering on both sides.
- Buffering is about 2 frames on the server and about 3 frames on the client, including about 0.5 frame of GPU/swap-chain delay (estimated range 0–2).
- Target network latency is ≤35 ms for 70% of players.
- **Playtest findings:**
  - Gunfights often came down to a 20–50 ms difference in reaction time.
  - Skilled players noticed a change of about 10 ms in peeker's advantage, and 20 ms felt very impactful.
  - Between evenly matched players, a 10 ms shift moved duel win rates up to about 90% for one side.

**What this means for inference:** the gap between players that decides a fight (20–50 ms) is smaller than the peeker's advantage (71–141 ms). It is also smaller than the variation from FPS, ping and system latency (NVIDIA showed 8 ms of latency changed aim-task time measurably). Match data contains no peek direction, FPS, ping per engagement or input timings. **So no in-match timestamp can be attributed to a player's RT without large confounding.**

### 2.2 Round timers (turbosmurfs.gg, current to patch 13.04, Aug 2026) [VERIFIED, secondary]

| Timer | Duration |
|---|---|
| Buy phase | 30 s, or 45 s on the first round of each half and in overtime |
| Action phase | 100 s |
| Post-plant | 45 s |
| Plant | 4 s |
| Defuse | 7 s, with a 3.5 s checkpoint |

**[UNCERTAIN]** It is not documented whether Riot's `timeSinceRoundStartMillis` (henrikdev: `time_in_round_in_ms`) counts from the start of the buy phase or the action phase. Check it empirically: kills cannot happen behind the barriers, so if many first kills fall below 30,000 ms, the field counts from the action phase.

### 2.3 Theoretical time-to-kill table [DERIVED]

Assumptions:
- Fire rate and damage values come from Liquipedia (Vandal, current) and PC Gamer (Apr 2020, closed beta).
- Some weapons have been rebalanced since then [UNCERTAIN, verify against the current patch]: Guardian fire rate is now 5.25 (was 6.5), Stinger was nerfed, and Sheriff and Ghost damage shifted slightly.
- Target has 150 effective HP (100 HP + 50 heavy armor), or 100 HP with no armor.
- TTK = (shots − 1) / fire rate. The first shot lands at t = 0, and every shot hits at the closest range band. PC Gamer counts n/rate instead, which adds one interval.
- Recoil, spread, movement inaccuracy and range falloff are ignored, so **real TTK is longer**.

| Weapon | Fire rate (rps) | Head / Body damage | Heads to kill (150) | TTK heads (ms) | Bodies to kill (150) | TTK bodies (ms) | Bodies to kill (100) | TTK (100 HP, ms) | Shot interval (ms) |
|---|---|---|---|---|---|---|---|---|---|
| Vandal | 9.75 | 160 / 40 | 1 | 0 | 4 | 308 | 3 | 205 | 103 |
| Phantom (0–15 m) | 11 | 156 / 39 | 1 | 0 | 4 | 273 | 3 | 182 | 91 |
| Spectre (close) | 13.33 | 78 / 26 | 2 | 75 | 6 | 375 | 4 | 225 | 75 |
| Odin (pre-ramp) | 12 | 95 / 38 | 2 | 83 | 4 | 250 | 3 | 167 | 83 |
| Bulldog | 9.15 | 116 / 35 | 2 | 109 | 5 | 437 | 3 | 219 | 109 |
| Guardian | 5.25 | 195 / 65 | 1 | 0 | 3 | 381 | 2 | 190 | 190 |
| Sheriff (≤30 m) | 4 | 160 / 55 | 1 | 0 | 3 | 500 | 2 | 250 | 250 |
| Ghost | 6.75 | 105 / 30 | 2 | 148 | 5 | 593 | 4 | 444 | 148 |
| Classic | 6.75 | 78 / 26 | 2 | 148 | 6 | 741 | 4 | 444 | 148 |
| Frenzy | 10 | 78 / 26 | 2 | 100 | 6 | 500 | 4 | 300 | 100 |
| Marshal | 1.5 | 202 / 101 | 1 | 0 | 2 | 667 | 1 | 0 | 667 |
| Operator | 0.75 | 255 / 150 | 1 | 0 | 1 | 0 | 1 | 0 | 1333 |

**Takeaway.** For a rifle, the gap between a one-tap kill (0 ms) and a four-body-shot kill (308 ms) is larger than the whole range of human RT differences. Any inter-kill timing metric must be **weapon-adjusted**: subtract the theoretical minimum TTK for the weapon in `finishing_damage.damageItem`. Even then it mixes in aim, recoil control and target movement. Riot's Phantom vs. Vandal data drop (2023, more than 4M matches) [VERIFIED] supports conditioning on weapon and distance: about half of Phantom kills happen within 15 m, while Vandal kills are spread evenly across distances.

---

## 3. What match data actually contains

### 3.1 Data inventory

- **Riot VAL-MATCH-V1** [VERIFIED; schema mirror and developer docs]:
  - `KillDto` has `timeSinceGameStartMillis`, `timeSinceRoundStartMillis`, `killer`, `victim`, `victimLocation`, `assistants`, `finishingDamage` (`damageType`, `damageItem`, `isSecondaryFireMode`), and `playerLocations[]` with `puuid`, `viewRadians` and `location` for **every player at the moment of each kill**.
  - `DamageDto` has `receiver`, `damage`, `legshots`, `bodyshots` and `headshots`, with **no timestamp**. These are per-round aggregates for each attacker-receiver pair.
  - `RoundResultDto` has `plantRoundTime` and `defuseRoundTime`.
- **henrikdev v4** (unofficial) mirrors this: kills have `time_in_round_in_ms` and `time_in_match_in_ms`, and `damage_events` carry no timestamp [VERIFIED].
- **Access** [VERIFIED; developer.riotgames.com]:
  - Personal-key apps are not supported for VALORANT.
  - Production keys with RSO opt-in are required to show player stats.
  - No scouting, no real-time data that changes in-game behavior, no MMR/ELO alternatives, and no de-anonymizing players who hide their names.
- **Overwolf GEP** [VERIFIED]:
  - Events include kill, death, headshot, kill_feed and round_phase, plus a per-round `round_report` with damage, hits and damage received.
  - There are **no shot or fire events** and no documented timestamps, though the app can stamp events on arrival.
  - From 1 Nov 2026, Overwolf only approves apps that use Overwolf monetization.

**Consequence:** "time from first damage to return damage" and true per-duel TTK are **not computable** from the APIs. Only kill-to-kill timing is possible.

### 3.2 Proxy metrics, ranked by validity and usefulness

All proxies measure **composite engagement speed**: RT, decision time, movement, aim, TTK, positioning, netcode and teammates. Name them in the UI as such, for example "Engagement speed", and not as "Reaction time". Standard filters for all of them:
- Exclude kills by abilities and ultimates (`damageType != "Weapon"`).
- Exclude spike and fall deaths.
- Exclude rounds marked AFK or with penalties.
- Report the median and IQR per player, with sample counts. Skip anything with n < 20.

**1. Trade time (team reaction speed). Best overall proxy.**
- **Formula:** for each death of player A (victim) killed by enemy E at time t_d, find the first later kill where `victim == E` and the killer is A's teammate, at t_t. Then `trade_ms = t_t − t_d`. It counts as a trade if `trade_ms ≤ W`. Report it per trading player and per team.
- **Window W:** common definitions are 3–4 s, and a kill 7 s later is not a trade (esports.net KAST explainer) [VERIFIED]. Make W a parameter, default 3000 ms with a 5000 ms sensitivity check. The window vlr.gg and rib.gg use is not published [UNCERTAIN].
- **Fields:** `round`, `time_in_round_ms`, `killer`, `victim`, team map.
- **Validity:** medium for team coordination and refrag speed, low for individual RT. It includes the trader's travel and peek time, and whether they were even in position. Trade rate (the share of deaths traded within W) is more robust than mean trade time.
- **Caveats:** the trader may already have been fighting E before A died. It is correlated with positioning and comms. It is useful for this dashboard's coordination pillar as well.

**2. Weapon-adjusted multi-kill interval (individual mechanical speed).**
- **Formula:** for consecutive kills k_i and k_{i+1} by the same killer in the same round with gap below about 3 s: `excess_ms = (t_{i+1} − t_i) − TTK_min(weapon_{i+1}, armor)`.
- **Optional yaw-rate add-on:** use `playerLocations` to get the killer's `viewRadians` at both kill events. Then `yaw_rate = |wrap(Δθ)| / Δt` in rad/s, a lower bound on turn speed.
- **Fields:** kill timestamps, killer, `damageItem`, victim armor (`economy.armor` of the victim, which is approximate), and `playerLocations[].viewRadians`.
- **Validity:** low to medium. It reflects target switching, spray transfer and acquisition speed. The second victim's position matters: they may have been in view already, or walking into the crosshair.
- **Caveats:**
  - Only multi-kill rounds qualify, so the sample is small and biased toward good rounds.
  - Yaw is in 2D only, with no pitch.
  - The view angle is sampled only at kill moments, so a 360-degree turn looks like 0.
  - Ability-assisted kills (flashes) shorten intervals.
  - Treat the yaw-rate add-on as experimental [UNCERTAIN: viewRadians reliability not verified].

**3. Duel conversion under mutual damage (reaction outcome, untimed).**
- **Formula:** for each killer-victim pair in a round, take the `damage` records in both directions. The share of mutual-damage duels the player wins measures who wins close fights, a proxy for "who shot first or better".
- **Fields:** `damage[]` per round per player, plus kills.
- **Validity:** medium for duel quality and none for timing. It is aggregated per round, so it cannot tell whether the damage came from the same engagement.
- **Caveats:** multiple engagements with the same enemy in one round get merged.

**4. Opening-duel timing and win rate.**
- **Formula:** first kill of each round, measured as `t_first − round_start_offset`. Report the player's first-kill and first-death rates with the time distribution.
- **Fields:** kills, round number, side (`winningTeamRole` or team side).
- **Validity:** low for RT. It mostly reflects pace, role (duelist vs. sentinel) and team strategy. The win-rate component is a recognized performance stat, and the timing describes play style.
- **Caveats:** depends on the buy-phase offset (§2.2) and is heavily role-dependent.

**5. Headshot-kill share on one-tap weapons (crosshair-placement proxy, not RT).**
- **Formula:** for Vandal, Sheriff and Guardian kills, `headshots / (head + body + leg)` from the killer's damage on that victim. Optionally use the share of kills where the victim took exactly one headshot and no other hits.
- **Validity:** medium for crosshair placement and first-shot precision. Coaches weigh this skill more heavily than raw RT (see §5).
- **Caveats:** damage hit counts are not per shot fired. Misses are not recorded, so true accuracy is not available.

**6. Time-alive after enemy contact / survival time.**
- **Formula:** time from the round's first kill (by either team) to the player's death.
- **Validity:** low. It mixes positioning and role.
- **Use:** for context only.

**Rejected:**
- "Damage-received to return-fire" latency: no damage timestamps exist.
- Per-duel TTK: damage cannot be tied to a time.
- Any "reaction time in ms" headline derived from match data: this is not defensible.

### 3.3 Statistical handling

- Use the **median and IQR**, or mean 1/t (speed), following Basner & Dinges. Avoid means, because the distributions are right-skewed with long tails.
- Normalize within **weapon × distance band × side** before comparing across matches. Distance comes from killer and victim locations at the kill.
- Show a confidence or sample-size badge. Most players have fewer than 10 multi-kills per match.
- Track trends per player across matches with rolling medians, not single-match values.

---

## 4. External measurement and ingestion

### 4.1 Options, ranked by practicality for a Pandas dashboard

1. **Own browser PVT or simple-RT test (recommended primary source).**
   - Model it on WPI's open-source Reflex tool [VERIFIED]: stimulus color change after a random 1–3 s, about 10 trials, early clicks flagged, CSV output.
   - Use a 3-minute PVT variant with 2–10 s random intervals for fatigue tracking.
   - Record `performance.now()` timestamps, display Hz and input device. Subtract a constant device-latency estimate, for example about 18 ms as in Woods 2015, or leave it uncorrected and only compare within the same device.
   - Run it pre-session and post-session to capture fatigue, sleep and caffeine effects.
2. **KovaaK's stats CSVs.**
   - Files are written per run to `...\steamapps\common\FPSAimTrainer\FPSAimTrainer\stats\` and named `<Scenario> - Challenge - YYYY.MM.DD-HH.MM.SS Stats.csv`.
   - They contain key-value summary rows such as `Kills:`, `Avg TTK:`, `Score:`, `Sens Scale:`, `Horiz Sens:`, `FOV:`, `Input Lag:` and `Max FPS (config):` [VERIFIED from the nahuef/statsViewer test fixture].
   - A per-kill table with columns such as Kill #, Timestamp, Bot, Weapon, TTK, Shots, Hits and Accuracy appears above the summary [UNCERTAIN: commonly reported, not verified here].
   - The parser must handle the mixed table-plus-key-value layout.
3. **Aim Lab.** Research-grade data exists (Listman 2021 used Statespace data), but no public per-user export API was found [UNCERTAIN]. Fall back to manual entry or a CSV template.
4. **Human Benchmark.** No export was found [UNCERTAIN]. Use manual entry of the session average.
5. **System latency.** VALORANT supports NVIDIA Reflex [UNCERTAIN, believed true]. The Reflex Latency Analyzer, or PC latency from GeForce overlays, can log system latency, a key confounder (§1.2 NVIDIA). Log it per session as metadata.
6. **Overwolf in-game events.** Kill and death events can be stamped with local arrival time. This is redundant with the Riot API and adds monetization and policy constraints, so it is not recommended for v1.
7. **Input logging (mouse/keyboard hooks) and eye tracking.** Research-grade options include a 1000 Hz EyeLink (Yang 2025) or the NVIDIA FirstPersonScience/FPSci platform for controlled aim tasks.
   - Running input hooks alongside VALORANT can conflict with Vanguard anti-cheat, and Riot policy bars real-time behavior-changing tools [UNCERTAIN regarding Vanguard; the policy is VERIFIED].
   - Use these only in offline lab sessions, not during ranked play.

### 4.2 Proposed CSV schemas

`rt_trials.csv` (one row per trial; long format suits Pandas):

```
player_id, session_id, source, task_type, trial_idx, timestamp_utc,
stimulus_delay_ms, rt_ms, is_false_start, is_lapse,
device, display_hz, est_device_latency_ms
```

- `source` is one of: `pvt_web`, `reflex`, `humanbenchmark`, `kovaaks`, `aimlab`, `manual`.
- `task_type` is one of: `simple`, `choice`, `pvt`, `aim_click`, `aim_track`.
- `is_false_start` means rt < 100 ms.
- `is_lapse` means rt ≥ 500 ms (Basner & Dinges 2011).

`rt_sessions.csv` (one row per session; context and confounders):

```
player_id, session_id, timestamp_utc, source, scenario, n_trials,
median_rt_ms, mean_speed_1_over_s, lapses, score, accuracy_pct, avg_ttk_s,
sens, fov, sleep_hours, caffeine_mg, hours_played_today, system_latency_ms,
pre_or_post_match, linked_match_id
```

- `score`, `accuracy_pct` and `avg_ttk_s` are for aim trainers.
- `linked_match_id` joins sessions to Riot match data, so RT trends can be plotted next to in-game engagement-speed proxies.

**Join strategy:** link each session to the nearest match by `player_id` and time (`pd.merge_asof` on timestamp, tolerance about 2 h). Expect weak correlation between RT and in-game outcomes, consistent with Pluss 2020.

---

## 5. Expert and coach takeaways

- **Crosshair placement beats raw reaction.** Coaching material argues that pre-aiming where heads will appear lets you shoot with minimal mouse movement, gaining time that RT cannot (Dignitas, KomadKO, 2022) [VERIFIED, opinion]. Many guides call it the "skill that actually matters" (e.g., a Mar 2026 guide on calcioefinanza.it, not fetched) [UNCERTAIN].
- **The science agrees on emphasis.**
  - Pros are not faster at simple RT but are faster at choice RT and aim movement (Pluss 2020).
  - Experts aim with fewer saccades and corrective fixations (Yang 2025).
  - Older players offset slower speed with strategy (Thompson 2014).
- **But milliseconds still decide fights.** Riot's playtests found 20–50 ms RT differences often decide duels, and players notice about 10 ms changes in peeker's advantage. RT matters mostly when crosshair placement and positioning are equal.
- **Mainstream framing.** RT helps in aim duels and in turning away from flashes, but communication, coordination and anticipating danger matter as much. RT declines with age, so veteran pros lean on other skills (Insider Gaming) [VERIFIED, opinion].
- **Dashboard design implication.** Show RT, from external tests, as a **readiness or fatigue indicator**: lapses, sleep and caffeine context, and trends over time. Pair it with in-game crosshair-placement proxies (§3.2 #5) and team-speed proxies (trade time). Avoid a single "reaction time" score derived from match data.

---

## 6. Open questions to verify before building

1. Whether `timeSinceRoundStartMillis` includes the buy phase (check empirically, §2.2).
2. Current-patch fire rate and damage for every weapon. Pull them from valorant-api.com or the in-game Arsenal rather than the 2020 PC Gamer table.
3. Reliability of `viewRadians` in `playerLocations`, and whether it is present for all players at every kill.
4. Exact KovaaK's per-kill CSV header.
5. Whether VALORANT exposes Reflex latency stats that can be logged.
6. Whether a production Riot key with RSO is feasible. Without one, the unofficial henrikdev API is the de facto source, with its own terms.

---

## Sources

- Riot Games Technology, "Peeking into VALORANT's Netcode" (deWet & Straily): https://technology.riotgames.com/node/111
- Riot Games Technology, "VALORANT's 128-Tick Servers": https://technology.riotgames.com/node/112
- Riot Developer Portal, VALORANT docs and policies: https://developer.riotgames.com/docs/valorant
- VAL-MATCH-V1 schema mirror: https://glama.ai/mcp/servers/@chirpon9/riot-docs-mcp/blob/bd23bbcbe155efed4c6774a7dde0bb8020d76191/src/riot_docs/val-match-v1.md
- HenrikDev unofficial API, match v4: https://docs.henrikdev.xyz/api-reference/valorant/get-match-details-v4
- Overwolf GEP, VALORANT: https://dev.overwolf.com/ow-native/live-game-data-gep/supported-games/valorant
- Riot, "VALORANT Data Drop: Phantom vs. Vandal" (2023): https://playvalorant.com/en-us/news/dev/valorant-data-drop-phantom-vs-vandal/
- Liquipedia, Vandal: https://liquipedia.net/valorant/Vandal
- PC Gamer, Valorant gun damage guide (Apr 2020): https://www.pcgamer.com/valorant-guns-damage-recoil-guide
- turbosmurfs.gg, Valorant round timers (Aug 2026): https://turbosmurfs.gg/article/how-long-is-a-valorant-game
- Woods et al. (2015), Factors influencing the latency of simple reaction time, Front. Hum. Neurosci.: https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2015.00131/full
- Pluss et al. (2020), Perceptual-motor abilities underlying expertise in esports, J. Expertise: https://www.journalofexpertise.org/articles/volume3_issue2/JoE_3_2_Pluss_etal.pdf
- Thompson, Blair & Henrey (2014), PLOS ONE (via ScienceDaily): https://sciencedaily.com/releases/2014/04/140414172240.htm
- Basner & Dinges (2011), Maximizing sensitivity of the PVT to sleep loss, SLEEP: https://www.med.upenn.edu/uep/assets/user-content/documents/Basner2011-MaximizingsensitivtyofthePVTtosleeploss.pdf
- Rogers et al. (2024), Caffeine and FPS esports players, Front. Sports Act. Living: https://www.frontiersin.org/journals/sports-and-active-living/articles/10.3389/fspor.2024.1437700/full
- Caffeine + TeaCrine + Dynamine in egamers (2021), Cureus (PubMed): https://pubmed.ncbi.nlm.nih.gov/35103121/
- Dye, Green & Bavelier (2009), via ScienceDaily: https://sciencedaily.com/releases/2009/12/091217183448.htm
- Listman et al. (2021), Long-term motor learning with Aim Lab data, Front. Hum. Neurosci.: https://www.frontiersin.org/articles/10.3389/fnhum.2021.777779
- Spjut, Boudaoud & Kim (2021), First-person aiming at low latency (NVIDIA): https://arxiv.org/abs/2105.10498
- Xu & Claypool (WPI), Reflex reaction-time tool: https://web.cs.wpi.edu/~claypool/papers/reflex-qomex-25/paper.pdf
- SR Research case study on Yang et al. (2025), eye tracking in FPS players: https://www.sr-research.com/case-studies/eye-tracking-expert-esports-players/
- Cyma-Wejchenig et al. (2024), Electronics 13(12):2328 (MouseAccuracy test, esports vs. non-players): https://mdpi.com/2079-9292/13/12/2328
- Blur Busters, Input Lag and the Limits of Human Reflex: https://www.blurbusters.com/human-reflex-part1-input-lag-and-the-limits-of-human-reaction-time
- Insider Gaming, reaction time in CS2/Valorant (Human Benchmark stats, TenZ): https://insider-gaming.com/what-is-reaction-time-and-does-it-make-you-better-at-cs2-or-valorant/
- Dignitas, Crosshair placement guide (2022): https://dignitas.gg/articles/improving-aim-in-valorant-crosshair-placement
- esports.net, What is KAST (trade window): https://www.esports.net/wiki/guides/what-is-kast-valorant/
- nahuef/statsViewer (KovaaK's stats file format): https://github.com/nahuef/statsViewer
