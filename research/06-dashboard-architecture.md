# 06 — Dashboard Design, Pandas Data Architecture, and Open-Source Prior Art

Research date: 2026-11-30. Research only; nothing has been built.
Legend: **[VERIFIED]** checked against a fetched source this session. **[UNCERTAIN]** from memory or inference; check it before relying on it.

---

## 0. Key findings (read first)

1. **The API has no "shots fired" field, so true accuracy (hits ÷ shots) cannot be computed from it.** Riot match-v1 and HenrikDev v4 give only head, body and leg *hit* counts per damage event. "Accuracy" has to mean hit-location distribution (HS%, BS%, LS%) plus derived proxies. An Overwolf developer thread confirms that shots-fired events were not available, which blocks a real accuracy calculation. **[VERIFIED]**
2. **The match JSON has no reaction-time field.** Tools that report reaction time (OP.GG's replay analysis shows reaction time, aim settle time and prefire rate) parse **replay files** with per-tick view and visibility data. They do not use the match API. **[VERIFIED: OP.GG feature list]** Leetify's CS stats separate *Time to Damage* (first sighting to first damage, capped at 1 s, median) from true reaction time, and say TTD is not reaction time. **[VERIFIED]** From match JSON alone, the dashboard can only show **proxies** (see §4.2). Label them honestly, for example "engagement speed proxy", and don't call them "reaction time".
3. **The match data supports team coordination metrics well.** Each kill carries `time_in_round_in_ms`, killer, victim, assistants, victim location, and **every player's location and view angle at the moment of the kill**. Trades, refrags, spacing, assists and multi-kill sequences can all be derived. **[VERIFIED: Henrik v4 schema, Riot KillDto]**
4. **Access:** Riot's official VALORANT API does **not** accept personal-key applications. It needs a production key and an RSO opt-in flow. **[VERIFIED]** For a student project, HenrikDev's unofficial API (key passed in the `Authorization` header or as the `api_key` query parameter) is the practical source. Synthetic data with the same schema is the fallback (§6).
5. **The best architectural reference is awpy (CS2).** It parses a demo into separate event tables (`rounds`, `kills`, `damages`, `shots`, `grenades`, `ticks`…) and computes stats (ADR, KAST, trades, impact, rating) as functions over those tables. Since v2 it uses **Polars**, not pandas. **[VERIFIED]** Copy the table-per-event design and the stats-as-pure-functions pattern.

---

## 1. Open-source prior art survey

| Project | URL | What it does | Data model / stack | Reusable patterns | Status |
|---|---|---|---|---|---|
| **awpy** (Xenopoulos) — CS2 | github.com/pnxenopoulos/awpy · awpy.readthedocs.io | Parses CS2 demos into event tables; stats module | Polars DFs: `rounds` (round_num, start, freeze_end, end, winner, reason, bomb_plant, bomb_site), `kills` (~41 cols incl. attacker/victim/assister X/Y/Z, weapon, assistedflash), `damages` (~22 cols, attacker/victim pos, dmg_health_real, armor), `shots`, `bomb`, `smokes`, `infernos`, `grenades`, `footsteps`, `ticks`, plus `events` dict keyed by event name | `stats.adr()`, `kast(trade_length_in_seconds=3.0)`, `calculate_trades(trade_length_in_seconds=5.0)` adds a `was_traded` bool, `impact()`, `rating()` (HLTV-style linear coefficients). Every function takes a `Demo` and returns a tidy DF. | Active **[VERIFIED]** |
| **HenrikDev unofficial-valorant-api** | github.com/Henrik-3/unofficial-valorant-api · docs.henrikdev.xyz | REST proxy for match history, match details (v2/v4), stored matches, MMR, and a VLR wrapper | JSON. v4 `data` = metadata, players, observers, coaches, teams, rounds, kills | Primary data source for this project. Rate limits are set per key and reported in `X-RateLimit-*` response headers. | Active **[VERIFIED]**. The docs did not show the exact per-tier numbers. **[UNCERTAIN]** |
| **vlrggapi** (axsddlr) | github.com/axsddlr/vlrggapi | FastAPI scraper for vlr.gg: `/v2/match/details` returns per-map stats, rounds, economy, veto, kill matrix | FastAPI + httpx + selectolax + cachetools. Envelope `{"status","data":{segments}}` | Good model for TTL caching and per-IP rate limits. Pro-match aggregates only; **no x/y coordinates**. | Public Vercel host **down** (free tier exceeded), so self-host **[VERIFIED]** |
| **vlrdevapi** | pypi.org/project/vlrdevapi | Typed Python client for VLR.gg: series economy and buy matrices, kill-feed, player stats | Pydantic models; **exports straight to pandas, Polars or Parquet**; built-in 3 req/s limiter | Simplest path to pro-scene comparison data | v3.1.2, released Nov 13 2026, MIT **[VERIFIED]** |
| **Valorant-Zone-Stats** (LouisAsanaka) | github.com/LouisAsanaka/Valorant-Zone-Stats | Per-zone kills and deaths on each map, zones colored by K/D, attack/defense filter | PySide2 desktop app, Shapely polygons (hand-drawn), SQLite `matches.db`, map images from valorant-api.com | **Zone aggregation** (point-in-polygon on kill locations) beats raw heatmaps when n is small | Older; Python 3.8 **[VERIFIED]** |
| **Practistics / valorant-data-extraction** (tam0w) | github.com/tam0w/valorant-data-extraction | OCR of the scoreboard, summary and round timeline in private scrims, saved to CSV | Python 3.11, optional CUDA, needs 1080p | Shows scrims are otherwise invisible to the APIs. Schema lives in `docs/DATA_STRUCTURE.md`. | Not actively developed **[VERIFIED]** |
| **ray-cw Valorant stat tracker** | ray-cw.github.io/valorant/analysis/valorant-stat-tracker | Tournament stats pulled from the Henrik API into 2 CSVs, then Tableau | `maps.csv` (1 row per map) and `performances.csv` (1 row per player-map: ACS, KAST, ADR, HS/BS/LS%, FK/FD, clutches) | A clean two-grain split (map grain vs player-map grain) | Blog **[VERIFIED]** |
| **gangrel2321 Valorant analytics** | gangrel2321.github.io/2022-07-22-valorant-analytics | Agent and composition meta over patches | SQLite (Matches, Games, Game_Rounds, Game_Scoreboard), `pd.read_sql_query`, KMeans to find patch milestones, seaborn bars | Relational SQLite-to-pandas loading | Blog **[VERIFIED]** |
| **Prakhosha VCT 2022 playstyle** | prakhosha.github.io/Valorant-VCT-2022-Player-s-Playstyle-Analysis | Playstyle groups of pro players | vlr.gg Kaggle data. Features APR, FKPR, FDPR, plus a derived clutch-situation frequency; StandardScaler, then t-SNE | Rate-normalized features; dropped features that correlate with rating. Uses correlation heatmaps and a t-SNE scatter, **no radars**. | Blog **[VERIFIED]** |
| **VCT 2024 Pacific/EMEA round data** (IEEE DataPort) | ieee-dataport.org/documents/valorant-champions-tour-2024-pacific-and-emea-round-data | 1,301 rounds: ult availability, loadout value, round winner; map-level buy counts; Elo | CSV/XLSX, CC BY 4.0, needs login | Economy-to-round-win modeling reference | **[VERIFIED]** |
| **Riot VCT Data Drop** | playvalorant.com/en-us/news/dev/valorant-data-drop-vct-2023 | Riot-released aggregate pro data | — | Possible pro-baseline source **[UNCERTAIN: contents not fetched]** | — |
| Other wrappers | valaw (Jet612), valo-api (PyPI), unofficial-valorant-api-py | Python wrappers over Riot or Henrik | — | Optional; plain `httpx` is enough | **[UNCERTAIN: maintenance not checked]** |

**Takeaways:** No well-known open-source Python project builds *player-performance dashboards from Riot or Henrik match JSON* with a tidy multi-table model. Existing projects either scrape pro aggregates (vlr.gg) or are single-purpose (zones, OCR). awpy is the clearest design to copy.

---

## 2. Source schema summary (what the JSON contains)

### Riot `val-match-v1` MatchDto **[VERIFIED]**
- `matchInfo`: matchId, mapId (asset path), gameVersion, gameLengthMillis, gameStartMillis, queueId, isRanked, seasonId…
- `players[]`: puuid, gameName, tagLine, teamId, partyId, characterId, competitiveTier, `stats{score, roundsPlayed, kills, deaths, assists, playtimeMillis, abilityCasts}`
- `teams[]`, `coaches[]`
- `roundResults[]`: roundNum, roundResult, roundCeremony, winningTeam, winningTeamRole, bombPlanter/Defuser, plantRoundTime, plantLocation, plantSite, plantPlayerLocations[], defuse*, roundResultCode, and
  - `playerStats[]`: puuid, score, `economy{loadoutValue, weapon, armor, remaining, spent}`, ability, and
    - `kills[]`: timeSinceGameStartMillis, timeSinceRoundStartMillis, killer, victim, victimLocation{x,y}, assistants[], `playerLocations[]{puuid, viewRadians, location{x,y}}`, `finishingDamage{damageType, damageItem, isSecondaryFireMode}`
    - `damage[]`: receiver, damage, legshots, bodyshots, headshots

### HenrikDev v4 match **[VERIFIED]**
- `data.metadata`, `data.players[]` (puuid, name, tag, team_id, party_id, agent, tier, `stats{score,kills,deaths,assists,headshots,bodyshots,legshots,damage{dealt,received}}`, `ability_casts`, `behavior{afk_rounds, rounds_in_spawn, friendly_fire}`, `economy`)
- `data.rounds[]` (id, result, ceremony, winning_team, plant, defuse, first_blood?, `stats[]` per player with `damage_events`, `economy`, `ability_casts`, was_afk…)
- `data.kills[]` (**already flattened at match level**): time_in_round_in_ms, time_in_match_in_ms, round, killer, victim, assistants, location{x,y}, weapon, secondary_fire_mode, `player_locations[]{player, view_radians, location}`
- Exact sub-field names inside `damage_events` and `economy` were not fully listed. **[UNCERTAIN]** Inspect one real response before writing the adapter.

**Design decision:** Write a thin **adapter layer** per source (`riot_v1.py`, `henrik_v4.py`, `synthetic.py`) that outputs one internal canonical schema (§3). Dashboard code only ever sees the canonical tables.

---

## 3. Proposed tidy schema (canonical tables)

Conventions: snake_case; `match_id`/`puuid` as `string[pyarrow]`; low-cardinality text as `category`; times as `int32` ms (`time_in_round_ms`); game coordinates as `float32`; booleans as `boolean` (nullable). Store as **Parquet**, one file per table, partitioned by `match_id` or by date.

| Table | Grain / PK | Columns (dtype) | Notes |
|---|---|---|---|
| `matches` | match_id | match_id (string), map_id (category), map_name (category), queue (category), is_ranked (boolean), game_version (string), season_id (category), started_at (datetime64[ns, UTC]), length_ms (int32), rounds_played (int8), winning_team (category) | One row per match |
| `players` | puuid | puuid (string), name (string), tag (string) | Slowly changing; latest name wins |
| `match_players` | (match_id, puuid) | team_id (category: Red/Blue), party_id (string), agent (category), tier (int8), score (int32), kills/deaths/assists (int16), headshots/bodyshots/legshots (int32), dmg_dealt/dmg_received (int32), afk_rounds (float32) | Match-level totals, kept to cross-check the event-level aggregations |
| `rounds` | (match_id, round_num) | round_num (int8), winning_team (category), winning_role (category: Attack/Defense), result_code (category: Elimination/Detonate/Defuse/Timer…), plant_time_ms (Int32), plant_site (category), planter_puuid (string), defuse_time_ms (Int32), half (int8), is_overtime (boolean) | `half` and `side` are derived |
| `player_rounds` | (match_id, round_num, puuid) | team_id, side (category), loadout_value (int16), spent (int16), remaining (int16), weapon (category), armor (category), score (int16), survived (boolean, derived), ability casts (int8 ×4), buy_type (category, derived: eco/semi/full) | Base grain for KAST, economy and per-round radar inputs |
| `kills` | kill_id = (match_id, round_num, seq) | time_in_round_ms (int32), time_in_match_ms (int32), killer_puuid, victim_puuid (string), killer_team, victim_team (category), weapon (category), damage_type (category), is_secondary_fire (boolean), victim_x, victim_y (float32), killer_x, killer_y (float32, looked up from player_locations), kill_distance (float32, derived), assistants (list → see below), is_first_blood (boolean), was_traded (boolean), is_trade (boolean), alive_ct_after / alive_t_after (int8) | Core event table. Get killer position by joining `kill_positions` where puuid == killer. |
| `kill_assists` | (kill_id, assistant_puuid) | — | Made with `explode` on `assistants` |
| `kill_positions` | (kill_id, puuid) | x, y (float32), view_radians (float32), is_alive (boolean), team (category) | **10 player snapshots per kill.** Drives spacing, crossfire and "who could have traded" metrics. Largest table (~10× kills). |
| `damage_events` | (match_id, round_num, attacker_puuid, receiver_puuid) | damage (int16), headshots/bodyshots/legshots (int8) | **No timestamp** in Riot or Henrik damage data **[VERIFIED for Riot DamageDto]**; aggregated per attacker→receiver per round |
| `plants_defuses` | (match_id, round_num, event) | time_ms, x, y, site, puuid + player positions | Optional |
| `maps_ref` | map_id | display_name, uuid, display_icon_url, x_mult, y_mult, x_add, y_add, callouts (JSON) | From valorant-api.com `/v1/maps` |
| `derived.player_match_metrics` | (match_id, puuid) | HS%, ADR, KAST, FK/FD, trade metrics, proxies | Feature table the dashboard reads |

### Pandas code patterns

**Normalize kills (Henrik v4: kills already flat):**
```python
kills = pd.json_normalize(m["data"]["kills"], sep="_")
kills.insert(0, "match_id", match_id)
kills["seq"] = kills.groupby("round").cumcount()
```

**Riot v1, nested 3 levels (rounds → playerStats → kills):** use `record_path` plus `meta` **[VERIFIED API]**
```python
kills = pd.json_normalize(
    match["roundResults"],
    record_path=["playerStats", "kills"],
    meta=["roundNum", ["playerStats", "puuid"]],   # careful: meta on nested lists
    errors="ignore", sep="_",
)
```
**[UNCERTAIN]** Meta paths through an intermediate list (`playerStats`) sometimes fail. A two-step approach is safer: normalize `playerStats` with `meta=["roundNum"]`, then `explode("kills")` and run `json_normalize` on the exploded column, using `pd.concat([df.drop(columns="kills"), pd.json_normalize(df["kills"]).set_axis(df.index)], axis=1)`.

**Explode per-kill player snapshots:**
```python
kp = kills[["kill_id", "player_locations"]].explode("player_locations", ignore_index=True)
kp = pd.concat([kp[["kill_id"]], pd.json_normalize(kp["player_locations"].tolist(), sep="_")], axis=1)
```

**Trades (time-windowed self-join; awpy defaults to 3 s for KAST and 5 s for trades):**
```python
TRADE_MS = 3000
k = kills[["match_id","round_num","kill_id","time_in_round_ms","killer_puuid","victim_puuid"]]
# For kill A (killer X kills teammate-of-Y), find a later kill B in the same round where victim == X within window
cand = k.merge(k, on=["match_id","round_num"], suffixes=("_a","_b"))
traded = cand[(cand.victim_puuid_b == cand.killer_puuid_a) &
              (cand.time_in_round_ms_b > cand.time_in_round_ms_a) &
              (cand.time_in_round_ms_b - cand.time_in_round_ms_a <= TRADE_MS)]
kills["was_traded"] = kills.kill_id.isin(traded.kill_id_a)      # victim of A got avenged
kills["is_trade"]   = kills.kill_id.isin(traded.kill_id_b)      # B is a trade kill
```
A round has at most about 10–15 kills, so the per-round self-join is cheap and easier to read than `merge_asof`.

**`merge_asof` alternative** (e.g., "most recent teammate death before this kill"):
```python
pd.merge_asof(kills.sort_values("time_in_round_ms"),
              deaths.sort_values("time_in_round_ms"),
              on="time_in_round_ms", by=["match_id","round_num","team"],
              direction="backward", tolerance=3000, allow_exact_matches=False)
```
Requirements **[VERIFIED pandas docs]**: both frames sorted ascending on `on`; `by` needs no sorting; `tolerance` must match the key type (int for ms); `direction` is backward, forward or nearest. Pitfall: sort globally by the `on` key, not by group then key.

**KAST:** build `player_rounds` and set flags K (killed ≥1), A (in `kill_assists`), S (`survived`), T (`was_traded` on the player's death). `kast = flags.any(axis=1).groupby(["match_id","puuid"]).mean()`.

**Performance tips**
- Convert to `category` immediately (agent, weapon, map, team, side). This cuts memory and speeds up groupby; pass `observed=True` in groupbys.
- Use `pd.ArrowDtype`/`string[pyarrow]` for IDs (pandas ≥2) and Parquet with pyarrow for round-trips.
- Avoid `apply` row-wise. Vectorize with merges and groupby-transform.
- Build lists of records and call `json_normalize` once per match (or concat a list of DFs once), never `df.append` in a loop.
- Cache raw JSON on disk (`raw/{match_id}.json`) so re-normalizing never hits the API.
- Scale: one competitive match has roughly 24 rounds, ~150–200 kills and ~1.5–2k kill_position rows. 1,000 matches means ~2M rows, which pandas handles fine. Switch to Polars or DuckDB only if you go past ~10⁷ rows. **[UNCERTAIN: estimates]**

---

## 4. Metric families and visualization recommendations

### 4.1 Accuracy (hit-distribution based)
**Computable:** HS%, BS%, LS% = hits by location ÷ total hits (as tracker sites and THESPIKE compute it **[VERIFIED]**); per-weapon HS%; HS% per round over time; HS% by distance band (kill distance from killer and victim positions, final blow only); damage per round (ADR); "first-blow lethality" proxy (share of kills where a single damage row from the killer had a headshot) **[UNCERTAIN: depends on damage-event granularity]**.

**Charts:**
- **Stacked 100% horizontal bar** (head/body/legs) per player or weapon. A Valorant-style body silhouette is a popular visual but low-precision. Use it as decoration next to the numbers.
- **Percentile bar ("bullet") against a reference population**, e.g. own last-N matches or a rank cohort. Easier to read than raw HS%.
- **Rolling line (match index on x)** with a 5- or 10-match rolling mean and a band. Shows form trends.
- **Distance-band small multiples** (0–10 m, 10–20 m, 20 m+) of HS%. Convert game units to meters (÷100 **[UNCERTAIN]**).

### 4.2 Reaction time (proxies only; label clearly)
The real value needs tick or replay data, which we don't have (see §0). Honest proxies from match JSON:
- **Time to first kill / first blood timing:** `time_in_round_ms` of the player's first kill in each round; FK and FD rates; Entry Success Rate = FB ÷ (FB + FD) **[VERIFIED: THESPIKE formula]**.
- **Duel outcome vs facing angle:** at kill time we have both players' `view_radians` and positions. Compute the victim's angular offset from the killer direction. If the victim wasn't facing the killer, the kill was likely off-angle or a flank. This approximates crosshair placement / "caught off-guard" rates. **[UNCERTAIN: needs validation; view angle is a single snapshot at death time]**
- **Refrag latency:** time between a teammate's death and the player's trade kill, given as a distribution. It reflects reaction plus positioning.
- If the team later adds an in-house measurement (a human-benchmark-style test, or the Aim Lab/KovaaK's exports), the reference range is simple visual RT ≈200 ms, humanbenchmark median ≈270 ms (includes system lag), fast ≈150 ms **[VERIFIED: Blur Busters]**.

**Charts:** **histogram or violin / ECDF** of the timing distributions (don't reduce them to a mean); **strip plot** per round; **boxplots across matches** (small multiples). The ECDF fits time-to-event data best because medians and percentiles can be read straight off it.

### 4.3 Team coordination
**Computable:** trade rate (team deaths traded within 3–5 s), traded-death %, refrag time, assist network (who assists whom: `kill_assists`), **kill matrix** (player × opponent, as on the vlr.gg Performance tab **[VERIFIED]**), spacing (mean pairwise teammate distance at each kill snapshot), "isolated death" rate (no alive teammate within R units at death), multi-kill windows, post-plant positions, numbers-advantage conversion (5v4 win %).

**Charts:**
- **Round timeline / kill-feed strip:** x = time in round (0–100 s plus post-plant), one row per player, markers for kills and deaths, connector lines for trades, a vertical line at the plant. The best single chart for coordination.
- **Win-probability-style "players alive" step chart** per round (5v5 → …), small multiples over all rounds.
- **Assist/trade network graph** (nodes = players, edge weight = assists or trades). Use sparingly; a **heatmap matrix** of the same data is often easier to read.
- **Kill matrix heatmap** (players × opponents, cell = kills − deaths, diverging color scale).
- **Spacing:** minimap scatter with teammate positions at the moment of a teammate's death (from `kill_positions`), plus a convex hull or lines to the nearest teammate.

### 4.4 Spatial (cross-cutting)
- **Map image:** valorant-api.com `/v1/maps` → `displayIcon` (minimap PNG, e.g. `https://media.valorant-api.com/maps/<uuid>/displayicon.png`) plus transform fields `xMultiplier`, `yMultiplier`, `xScalarToAdd`, `yScalarToAdd` and `callouts[]` (regionName, superRegion, location) **[VERIFIED]**. Example Ascent: xMult 0.00007, yMult −0.00007, xAdd 0.813895, yAdd 0.573242 **[VERIFIED]**. Join on `mapUrl` (e.g. `/Game/Maps/Ascent/Ascent`), which matches Riot's `mapId`. Note that codenames differ from display names: Split = `Bonsai` **[VERIFIED]**.
- **Transform formula (community convention) [UNCERTAIN — not found in official docs this session; validate by plotting callout `location`s onto the image]:**
  ```python
  u = game_y * x_mult + x_add   # note the x/y swap
  v = game_x * y_mult + y_add
  px, py = u * img_w, v * img_h   # normalized 0..1 → pixels (origin top-left)
  ```
  Test: plot every `callouts[].location` with the same transform; the labels should land on the right areas. If they don't, try without the swap.
- **Plotly rendering:** `fig.add_layout_image(source=url, xref="x", yref="y", x=0, y=1, sizex=1, sizey=1, sizing="stretch", layer="below")`, plus `scatter`/`histogram2dcontour` traces in normalized coordinates, with the y-axis reversed and `scaleanchor` set so pixels stay square **[VERIFIED: Plotly images doc]**.
- **Heatmap guidance:** with one player's data (dozens of kills), KDEs look misleadingly smooth. Prefer **scatter with kill/death glyphs**, **hexbin**, or **callout-zone choropleths** (aggregate by `callouts` regionName, the Valorant-Zone-Stats idea). Use KDE only for team or season aggregates.

### 4.5 Player profile (radar or not)
- Radar critiques **[VERIFIED: Significance magazine]**: only the radial distance carries data; the shape depends on the arbitrary axis order; lines join categorical values; overlapping polygons read poorly. Suggested alternatives: radial columns or lollipops, small multiples, grouped bars.
- If you use a radar anyway, follow **StatsBomb**: axes scaled to the 5th–95th percentile of a peer group; metrics normalized per unit of playing time (here **per round**); role-specific templates (Duelist / Initiator / Controller / Sentinel); and a distribution plot shown next to it **[VERIFIED]**.
- **Recommendation:** make the default profile view a **percentile bar list** (horizontal bars 0–100 with a 50th-percentile tick, grouped into Aim / Speed proxies / Teamplay / Economy). Offer a radar as an optional toggle that uses the same percentiles and a fixed axis order. OP.GG's six-axis "power graph" (Reflexes, Aim, Precision, Movement Discipline, Teamplay, Impact) is the commercial precedent **[VERIFIED]**.

### 4.6 What commercial and pro sites show (for layout inspiration)
- **vlr.gg match page:** Overview (K/D ±, HS%, FK/FD), Performance (kill matrix, multikills and clutches per round), Economy (bank and buy type per round: eco/semi-eco/semi-buy/full) **[VERIFIED]**.
- **OP.GG replay analysis:** 2D replay, movement heatmaps, aim stats (first-bullet accuracy, HS%, spray analysis), reaction time and settle time, utility utilization, round flow with trade status **[VERIFIED]**. These need replay files.
- **Riot Performance Score** (0–500): damage, adjusted kills and deaths, trades, assists, utility normalized per agent, plants and defuses **[VERIFIED]**. A good template for a composite "impact" score.
- **tracker.gg, rib.gg, Mobalytics:** feature pages not fetched this session **[UNCERTAIN]**. They are generally known for match history tables, per-match scoreboards, rank and percentile badges, and (rib.gg) pro-match 2D replays and economy graphs.

### 4.7 Suggested dashboard layout
1. **Header KPIs:** matches, win %, K/D, ADR, HS%, KAST, each with a percentile badge and a sparkline.
2. **Accuracy tab:** HS/BS/LS stacked bar, HS% trend line, per-weapon table, distance-band small multiples.
3. **Speed tab (proxies):** ECDFs of first-kill time and refrag latency; ESR; off-angle kill %.
4. **Coordination tab:** round timeline for a selected match and round, trade-rate bars, kill matrix, assist heatmap, spacing map.
5. **Map tab:** minimap with kills and deaths, a zone choropleth, side filter (attack/defense), round filter.
6. **Economy (bonus):** loadout value per round per team as a step line, with buy-type markers.
Global filters: player, date range, map, agent, side, queue.

---

## 5. Frontend stack options (with a pandas backend)

| Option | Pros | Cons | Fit |
|---|---|---|---|
| **Streamlit** | Fastest to build; pure Python; `st.cache_data` caches pandas frames; fragments re-run part of the page; native OIDC login (`st.login`) **[VERIFIED]** | Reruns the whole script on every widget change by default; linked brushing between charts is limited; looks like Streamlit unless you customize it | **Best for an MVP or prototype**, especially when it's built by 1–2 people |
| **Plotly Dash** | Callbacks with many inputs and outputs, so cross-filtering (click a kill on the map, the timeline highlights) is first-class; background callbacks for slow work; Dash Pages for multi-page apps; full CSS control **[VERIFIED]** | More boilerplate; callback graphs get complex; some auth features are Enterprise-only | **Best if interactive linked views are central** (map ↔ timeline ↔ table) |
| **Static HTML + exported JSON** (pandas → `to_json(orient="records")`/Parquet → Plotly.js, ECharts or D3) | Free hosting (GitHub Pages); fast; no server; full design control; D3 handles custom glyphs like round timelines best | Every interaction is written in JS; data must be pre-aggregated; no live API pulls | **Best for a polished portfolio piece** or a fixed dataset |
| Reflex / Panel / Shiny for Python | Alternatives | Smaller ecosystem for this use case | Not recommended |

**Recommendation:** Keep the pandas layer as a **pure library** (`ingest/ → normalize/ → metrics/` returning DataFrames, with no UI imports), and build it test-first. Start the UI in **Streamlit** with Plotly figures, using `st.plotly_chart` with selection events for basic cross-filtering **[UNCERTAIN: check the selection-event API in the current Streamlit version]**. If linked views become the core feature, port to **Dash**. The figure-building functions (`fig_minimap(df)`, `fig_round_timeline(df)`) can be reused unchanged, since both frameworks render Plotly figures. A static export (Plotly `fig.to_html(include_plotlyjs="cdn")` per view) is a cheap way to add a shareable demo.

ECharts and D3 aren't worth the extra cost unless the team specifically wants a JS frontend. **[Opinion]**

---

## 6. Synthetic data plan (for development without an API key)

**Goal:** a generator that emits **raw JSON in the HenrikDev v4 shape** (not canonical tables). That way the adapter, normalizer and metrics code all run on it exactly as they would on real data. Seed it for reproducibility (`np.random.default_rng(seed)`).

**Generative model (event simulation, per round):**
1. **Match setup:** pick a map from `maps_ref`; 10 players in 2 teams; agents drawn by role (1–2 duelists per team); a latent `skill` per player ~ N(0,1), and optionally `aim`, `speed` and `teamplay` latents correlated with skill (ρ≈0.5), so the dashboard has real signal to show.
2. **Round count:** first to 13; P(round win) = logistic(team skill diff + economy diff); overtime when tied at 12–12.
3. **Economy:** start at 800 credits on pistol rounds; win/loss bonuses (3000 win, 1900/2400/2900 loss streak); buy policy chooses eco, half or full by threshold; record `loadout_value`, `spent`, `remaining`. **[UNCERTAIN: check current credit values against the patch]**
4. **Kill events:** sample the number of deaths per round (winning team 0–4, losing team 3–5). Space kill times with an **inhomogeneous process**: a first-contact time ~ Gamma (mean ≈ 20–30 s on attack), then within-fight gaps ~ Exponential (mean ≈ 2–4 s) to create clustered trades, and a post-plant cluster. Pick the killer by softmax over `aim` among the alive players on the round-winning side, with noise. **[UNCERTAIN: parameters are educated guesses; tune by eye against real matches if any become available]**
5. **Trades:** after a death, with probability p_trade = sigmoid(teamplay of nearby teammates), schedule a revenge kill on the killer within Exponential(mean 1.5 s), capped at 5 s. This gives the coordination metrics a known ground truth to test against.
6. **Hit locations / accuracy:** for each damage event sample a Dirichlet-multinomial over (head, body, leg) with a player-specific mean HS% ~ Beta around 0.15–0.25 for typical ranked players (spread 0.08–0.35), body ≈ 0.65–0.75, legs ≈ 0.05–0.15. **[UNCERTAIN: no authoritative rank-level HS% distribution was found. One anecdote: Tracker Network placed 9.2% HS (Diamond 2) in the bottom 5% of players.]** Damage per hit by weapon (e.g., a Vandal head hit is lethal against armor).
7. **Positions:** sample `victim_x/y` from **callout locations** (from `maps_ref.callouts`) plus Gaussian jitter in game units, biased toward the site being attacked; sample teammate positions near their assigned callouts; `view_radians` pointing toward the killer with noise that scales with (1 − aim). Then the off-angle metric has a planted ground truth.
8. **Reaction proxy ground truth:** give each player a latent RT ~ ex-Gaussian (μ≈200 ms, σ≈25, τ≈50, broadly matching human visual RT ≈200–270 ms) and let it shift duel win probability and first-kill timing. The dashboard shouldn't show it as measured data, but it lets you check whether the proxies correlate with it.
9. **Emit JSON** in v4 shape (`data.metadata`, `players`, `rounds[].stats[]`, `kills[]` with `player_locations` for all 10 players); validate with a **pydantic/pandera** schema shared with the adapter.

**Testing:** property tests (deaths per round ≤ 10; kills sorted by time; a dead player never appears later in that round; credits never negative; total kills equal the sum of player kills). Then check that the metrics recover the planted parameters (trade rate ≈ p_trade, HS% ≈ latent HS%).

**Optional:** fit distributions from a handful of real HenrikDev matches later, then swap in empirical samplers (bootstrapping kill-time gaps). Tools like SDV are overkill for a nested event model; a hand-written simulator is easier to reason about. **[Opinion]**

---

## 7. Open questions and risks
- HenrikDev per-tier rate limits and whether the free key covers v4 match details **[UNCERTAIN]**. Check the dashboard after signing up.
- The minimap transform formula (x/y swap) needs a visual check **[UNCERTAIN]**.
- Whether `rounds[].stats[].damage_events` in v4 has any timestamp (Riot's DamageDto has none) **[UNCERTAIN]**.
- Terms of service: Riot requires player opt-in for apps built on its API; HenrikDev and vlr.gg scraping have their own terms. For a public deploy, show only the user's own or opted-in data.
- "Reaction time" will be scrutinized; the proxy labeling must be explicit.

---

## Sources
- awpy docs, parse demo example: https://awpy.readthedocs.io/en/latest/examples/parse_demo.html
- awpy stats module: https://awpy.readthedocs.io/en/latest/modules/stats.html
- awpy KAST/trade source: https://awpy.readthedocs.io/en/latest/_modules/awpy/stats/kast.html
- awpy repo: https://www.github.com/pnxenopoulos/awpy
- vlrggapi: https://github.com/axsddlr/vlrggapi
- vlrdevapi: https://pypi.org/project/vlrdevapi/
- tam0w valorant-data-extraction: https://www.github.com/tam0w/valorant-data-extraction
- Valorant-Zone-Stats: https://github.com/LouisAsanaka/Valorant-Zone-Stats
- ray-cw stat tracker: https://ray-cw.github.io/valorant/analysis/valorant-stat-tracker
- gangrel2321 analytics: https://gangrel2321.github.io/2022-07-22-valorant-analytics
- Prakhosha VCT 2022 playstyle: https://prakhosha.github.io/Valorant-VCT-2022-Player-s-Playstyle-Analysis
- IEEE DataPort VCT 2024 rounds: https://ieee-dataport.org/documents/valorant-champions-tour-2024-pacific-and-emea-round-data
- Riot VCT data drop: https://playvalorant.com/en-us/news/dev/valorant-data-drop-vct-2023
- HenrikDev unofficial API: https://github.com/Henrik-3/unofficial-valorant-api
- HenrikDev match v4 docs: https://docs.henrikdev.xyz/api-reference/valorant/get-match-details-v4
- HenrikDev rate limiting: https://docs.henrikdev.xyz/general/rate-limiting
- HenrikDev index: https://docs.henrikdev.xyz/llms.txt
- Riot val-match-v1 DTOs (mirror): https://glama.ai/mcp/servers/@chirpon9/riot-docs-mcp/blob/bd23bbcbe155efed4c6774a7dde0bb8020d76191/src/riot_docs/val-match-v1.md
- Riot VALORANT developer docs: https://developer.riotgames.com/docs/valorant
- valorant-api.com maps: https://valorant-api.com/v1/maps
- pandas json_normalize: https://pandas.pydata.org/docs/reference/api/pandas.json_normalize.html
- pandas merge_asof: https://pandas.pydata.org/docs/reference/api/pandas.merge_asof.html
- Plotly images: https://plotly.com/python/images/
- Streamlit vs Dash (Reflex blog, competitor-authored): https://reflex.dev/blog/streamlit-vs-dash-python-dashboards
- Plotly's comparison page: https://plotly.com/comparing-dash-shiny-streamlit
- Radar alternatives (Significance): https://significancemagazine.com/off-the-radar-here-are-some-alternatives/
- StatsBomb radars: https://blogarchive.statsbomb.com/articles/soccer/understanding-statsbomb-radars/
- Scott Logic radar critique: https://blog.scottlogic.com/2011/09/23/a-critique-of-radar-charts
- OP.GG VALORANT replay analysis: https://op.gg/valorant/replay?view=2d
- vlr.gg match page update: https://www.vlr.gg/2069/introducing-the-match-page-update
- Riot Performance Score: https://support.riotgames.com/en-us/valorant/gameplay/performance-score
- Overwolf shots-fired thread: https://discuss.developers.overwolf.com/t/valorant-events-for-all-shots-fired-not-just-hits-and-headshots/662
- THESPIKE "Fruitfulness of Riot API" pt 1: https://www.thespike.gg/news/the-fruitness-of-riot-api-part-1/387
- Leetify stats glossary (TTD vs reaction time): https://leetify.com/blog/leetify-stats-glossary
- Blur Busters, human reaction time: https://www.blurbusters.com/human-reflex-part1-input-lag-and-the-limits-of-human-reaction-time
- Dot Esports HS% article: https://dotesports.com/?p=958647
