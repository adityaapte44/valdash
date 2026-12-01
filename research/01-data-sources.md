# 01 — Data Sources & Raw Data Schema (VALORANT performance dashboard)

Research date: 2026-11-30. Scope: research only, nothing built.
Confidence markers: **[verified]** = read from a primary/spec source this session; **[secondary]** = third-party write-up; **[uncertain]** = not confirmed, verify before relying on it.

---

## 1. TL;DR

1. **Riot's official API (VAL-MATCH-V1) has the richest structured data** (per-kill timestamps, all 10 player positions + view direction at each kill, per-round damage with head/body/leg *hit* counts, economy, plant/defuse with positions). **But there are no personal/dev keys for VALORANT.** Match endpoints need a **production key**, which requires an approved public product plus **RSO (Riot Sign-On) opt-in** from each player whose data you show. Personal-use-only apps are explicitly prohibited. [verified]
2. **HenrikDev API** (unofficial, free key, 30 req/min basic) returns almost the same data (it repackages the game-client match details) in friendlier JSON, and it adds per-player totals for headshots/bodyshots/legshots, damage dealt/received, and AFK/friendly-fire. It's the practical choice for a prototype. It isn't endorsed by Riot, and its README asks for user consent and bans "big analytics projects." [verified/secondary]
3. **No API source gives shots fired, misses, crosshair data, reaction time, or tick-level movement.** "Accuracy" can only mean hit distribution (HS% of hits). It can't mean hits divided by shots.
4. **New since late 2025:** VALORANT now has **replays** (`.vrf` files, PC Patch 11.06, Sept 2025). They're stored locally in `%LOCALAPPDATA%\VALORANT\Saved\Demos` and expire at the next patch or after 21 days. Riot doesn't publish the format, but third parties (OP.GG replay analysis, the vrfkit/ValorantReplayInsights projects) now decode them into positions, shots, hit rate, first-bullet accuracy, and reaction time. This is the **only route to true accuracy and reaction time**, but the ToS status is grey and it's undocumented. [secondary, uncertain]
5. **Policy change (2026):** from **Oct 6, 2026**, Riot blocks game-memory access by unknown third-party apps across titles including VALORANT. Approved tools have a transition period until April 2027. Don't plan on memory-reading or overlay approaches. [verified, Riot support page]
6. **Pro data:** VLR.gg (scrape it, or use the self-hosted `vlrggapi`) has Rating, ACS, K/D/A, KAST, ADR, HS%, FK/FD, multikills, round results, and economy buckets, but no positions or kill timestamps. Kaggle "Valorant Champion Tour 2021–2026 Data" (ryanluong1) is the main pre-built pro CSV set.

---

## 2. Riot official API (developer.riotgames.com)

Schema source: Riot API OpenAPI spec mirrored at MingweiSamuel/riotapi-schema (auto-generated from the dev portal; fetched 2026-11-30). [verified]

### 2.1 Endpoints

| API | Path | Notes |
|---|---|---|
| VAL-MATCH-V1 | `GET /val/match/v1/matches/{matchId}` | Full MatchDto |
| VAL-MATCH-V1 | `GET /val/match/v1/matchlists/by-puuid/{puuid}` | `{puuid, history:[{matchId, gameStartTimeMillis, queueId}]}` |
| VAL-MATCH-V1 | `GET /val/match/v1/recent-matches/by-queue/{queue}` | Match IDs completed in the last 10 min (live shards) or 12 h (`esports` routing). NA/LATAM/BR share one list. Queues: competitive, unrated, spikerush, tournamentmode, deathmatch, onefa, ggteam, hurm, swiftplay, skirmish2v2, skirmishascension1v1/2v2, abilitydraftarena… |
| VAL-CONSOLE-MATCH-V1 | `/val/match/console/v1/...` | Same three endpoints for console (slightly smaller DTO: no gameVersion/region/premierMatchInfo/isObserver/accountLevel) |
| VAL-CONTENT-V1 | `GET /val/content/v1/contents?locale=` | ID→name maps for characters, maps (with `assetPath` matching `matchInfo.mapId`), equips (weapons), gameModes, acts, ceremonies, etc. |
| VAL-RANKED-V1 | `GET /val/ranked/v1/leaderboards/by-act/{actId}` | Immortal+ ladder: leaderboardRank, rankedRating, numberOfWins, competitiveTier; anonymized players lack name/puuid |
| VAL-STATUS-V1 | `GET /val/status/v1/platform-data` | Maintenance/incidents |
| ACCOUNT-V1 | `/riot/account/v1/accounts/me` (americas/europe/asia) | Gets the signed-in player's puuid after RSO |

Platform routing values: `ap, br, esports, eu, kr, latam, na`.

### 2.2 Exact MatchDto skeleton (VAL-MATCH-V1, PC)

```jsonc
{
  "matchInfo": {
    "matchId": "uuid", "mapId": "/Game/Maps/Ascent/Ascent",   // = valorant-api mapUrl / content assetPath
    "gameVersion": "string", "gameLengthMillis": 0, "region": "string",
    "gameStartMillis": 0, "provisioningFlowId": "string", "isCompleted": true,
    "customGameName": "string", "queueId": "competitive", "gameMode": "string",
    "isRanked": true, "seasonId": "uuid", "premierMatchInfo": {}
  },
  "players": [{
    "puuid": "string", "gameName": "string", "tagLine": "string",
    "teamId": "Red|Blue", "partyId": "string",            // partyId -> premade/stack detection
    "characterId": "uuid",                                // agent
    "competitiveTier": 0, "isObserver": false, "playerCard": "uuid",
    "playerTitle": "uuid", "accountLevel": 0,
    "stats": {
      "score": 0, "roundsPlayed": 0, "kills": 0, "deaths": 0, "assists": 0,
      "playtimeMillis": 0,
      "abilityCasts": { "grenadeCasts": 0, "ability1Casts": 0, "ability2Casts": 0, "ultimateCasts": 0 }
    }
  }],
  "coaches": [{ "puuid": "string", "teamId": "string" }],
  "teams": [{ "teamId": "Red", "won": true, "roundsPlayed": 0, "roundsWon": 0, "numPoints": 0 }],
  "roundResults": [{
    "roundNum": 0, "roundResult": "string", "roundCeremony": "string",
    "winningTeam": "Red", "winningTeamRole": "string", "roundResultCode": "string",  // e.g. Elimination/Detonate/Defuse
    "bombPlanter": "puuid", "bombDefuser": "puuid",
    "plantRoundTime": 0, "plantSite": "A",
    "plantLocation": { "x": 0, "y": 0 },
    "plantPlayerLocations": [{ "puuid": "string", "viewRadians": 0.0, "location": { "x": 0, "y": 0 } }],
    "defuseRoundTime": 0,
    "defuseLocation": { "x": 0, "y": 0 },
    "defusePlayerLocations": [ /* PlayerLocationsDto */ ],
    "playerStats": [{
      "puuid": "string", "score": 0,
      "kills": [{
        "timeSinceGameStartMillis": 0, "timeSinceRoundStartMillis": 0,
        "killer": "puuid", "victim": "puuid",
        "victimLocation": { "x": 0, "y": 0 },
        "assistants": ["puuid"],
        "playerLocations": [{ "puuid": "string", "viewRadians": 0.0, "location": { "x": 0, "y": 0 } }],
        "finishingDamage": { "damageType": "Weapon|Ability|Bomb|...", "damageItem": "uuid|ability slot", "isSecondaryFireMode": false }
      }],
      "damage": [{ "receiver": "puuid", "damage": 0, "legshots": 0, "bodyshots": 0, "headshots": 0 }],
      "economy": { "loadoutValue": 0, "weapon": "uuid", "armor": "uuid", "remaining": 0, "spent": 0 },
      "ability": { "grenadeEffects": "string", "ability1Effects": "string", "ability2Effects": "string", "ultimateEffects": "string" }
    }]
  }]
}
```

Notes:
- `LocationDto` has only **x, y as integers** (no z). `viewRadians` is a float (facing direction).
- `playerLocations` is a **snapshot of every living player at the moment of each kill** (and at plant/defuse). It isn't continuous tracking.
- The `damage` entries are **aggregated per (attacker, receiver, round)**. They aren't per-bullet and have no timestamps. `headshots/bodyshots/legshots` count **hits**, not shots.
- `ability.*Effects` is a string in the spec. In practice it's often null or sparsely populated **[uncertain]**. Ability *positions* aren't present.
- `deathmatch`: `teamId` is the player's puuid and `numPoints` = kills.
- There is no killer location field on KillDto. Get the killer's position from `playerLocations` by matching `puuid == killer`.

### 2.3 Fields most useful to the dashboard

| Dashboard theme | Fields |
|---|---|
| Accuracy (hit distribution) | `damage[].headshots/bodyshots/legshots`, `damage[].damage`, `finishingDamage.damageItem` (weapon), `economy.weapon` |
| Timing | `kills[].timeSinceRoundStartMillis` / `timeSinceGameStartMillis`, `plantRoundTime`, `defuseRoundTime`, `gameLengthMillis` |
| Coordination | `assistants[]`, kill timestamps (trades), `playerLocations` (spacing, positions at kills), `partyId`, plant/defuse player locations, `abilityCasts` |
| Economy | `economy.loadoutValue/spent/remaining/weapon/armor` per round |
| Outcome | `roundResultCode`, `winningTeam`, `teams[].roundsWon`, `score` (combat score) |

### 2.4 Access policy [verified unless noted]
- **No personal/development keys for VALORANT.** Riot's 2020 launch post says this is intentional. The current VALORANT docs say Personal Key Applications are not supported.
- **Production key:** apply on the dev portal with a working prototype and pitch. A secondary source (a 2022 gist) reports approval taking 2–3 months [secondary].
- **RSO required:** all VALORANT apps must get player opt-in via OAuth RSO, and RSO is only available to production keys. Players who haven't opted in must not have their data shown to others. The app has to show a disclaimer that linking an account makes the player's data public.
- **Prohibited:** personal-use-only apps (so "just for me" doesn't qualify), opponent scouting, MMR/ELO calculators, real-time in-game guidance, map-covering overlays, de-anonymizing hidden players, store tracking. **Allowed:** personal training tools showing a player's own match history (with opt-in), aggregate stats that don't single out players, community leaderboards.
- A Riot DevRel answer in GitHub issue RiotGames/developer-relations#560 says personal keys for one's own matches are "unlikely to happen," because Riot won't mint RSO clients per personal key.
- **Rate limits (generic Riot, not VALORANT-specific)** [secondary, apis.io profile, unverified by Riot]: production key 500 req/10 s and 30,000 req/10 min per routing value; dev key 20 req/1 s and 100 req/2 min. Method-level limits on match endpoints exist but aren't published here **[uncertain]**. 429 responses include Retry-After.
- **Match history depth:** matchlist returns recent history only. Exact depth isn't documented **[uncertain]**.
- **2026 change:** from Oct 6, 2026, game-memory access is blocked for unknown third-party apps (all Riot titles). Approved tools have until April 2027 to move to official APIs.

---

## 3. Unofficial / third-party sources

### 3.1 HenrikDev API (api.henrikdev.xyz)
- **Key:** generate one in the dashboard (api.henrikdev.xyz/dashboard), which requires joining their Discord. **Basic: 30 req/min (instant). Advanced/Enhanced: 90 req/min (application, 1–2 weeks). Production/custom: on request.** Premium plans also exist. Since v4, each call costs 1 plus 1 per upstream Riot request it triggers, and cache hits cost 1. Rate-limit headers: `X-RateLimit-Limit/Remaining/Reset`, `X-Cache-Status`. Auth goes in the `Authorization` header or the `api_key` query param.
- **Endpoints (v4):** `/valorant/v4/match/{affinity}/{match_id}`, `/valorant/v4/matches/{affinity}/{platform}/{name}/{tag}`, `/valorant/v4/by-puuid/matches/{affinity}/{platform}/{puuid}` (query: `mode, map, size, start`). v3 equivalents still exist. "Stored matches" v1 endpoints return a lighter, accumulated history (meta + per-player K/D/A, shots by body area, damage made/received, team rounds) that can reach further back than live history.
- **Also exposes VLR.gg-derived esports endpoints** (`get-vlr-match-details-v2`, events, teams, players).
- **v4 match schema (abridged, exact names):**
  - `metadata{match_id, map{id,name}, game_version, game_length_in_ms, started_at, is_completed, queue{id,mode_type,name}, season{id,short}, platform, premier, party_rr_penaltys[], region, cluster}`
  - `players[]{puuid, name, tag, team_id, platform, party_id, agent{id,name}, stats{score,kills,deaths,assists,headshots,bodyshots,legshots,damage{dealt,received}}, ability_casts{grenade,ability1,ability2,ultimate}, tier{id,name}, account_level, session_playtime_in_ms, behavior{afk_rounds, friendly_fire{incoming,outgoing}, rounds_in_spawn}, economy{spent{overall,average}, loadout_value{overall,average}}, customization{...}}`
  - `observers[]`, `coaches[]{puuid, team_id}`, `teams[]{team_id, rounds{won,lost}, won, premier_roster}`
  - `rounds[]{id, result, ceremony, winning_team, plant{round_time_in_ms, site, location{x,y}, player, player_locations[]}, defuse{...}, stats[]{player{puuid,name,tag,team}, ability_casts{grenade,ability_1,ability_2,ultimate}, damage_events[]{player,damage,headshots,bodyshots,legshots}, stats{score,kills,headshots,bodyshots,legshots}, economy{loadout_value, weapon{id,name,type}, armor{id,name}, remaining}, was_afk, received_penalty, stayed_in_spawn}}`
  - `kills[]{time_in_round_in_ms, time_in_match_in_ms, round, killer{...}, victim{...}, assistants[], location{x,y}, weapon{id,name,type}, secondary_fire_mode, player_locations[]{player, view_radians, location{x,y}}}`
  - Note the naming inconsistency: `ability1` at player level vs `ability_1` at round level.
- **ToS concerns:** not endorsed by Riot. Data comes from the game client's private match-details API, not the official dev API. The README asks for user consent and disallows "big analytics projects" and ToS-breaking uses. For a personal or academic dashboard over your own matches it's widely used. A public product would conflict with Riot's RSO/opt-in policy. **[uncertain legal standing]**

### 3.2 Game-client private API (pd.{shard}.a.pvp.net "match-details")
This is the source behind HenrikDev and the trackers. It needs the user's local Riot client tokens and is unsupported. Riot warned in June 2022 that it would ban users of unauthorized apps that pull hidden info (e.g. unmasking anonymous players). Not recommended directly.

### 3.3 Tracker.gg / Blitz / op.gg
These are approved RSO production apps. There's **no public VALORANT data API** for third parties. Scraping is against their ToS and players must opt in. Use them for manual validation only.

### 3.4 VLR.gg (pro matches)
- **Columns on match pages / stats:** Rating (VLR's own R2.0-style), ACS, K, D, A, +/–, KAST, ADR, HS%, FK, FD, FK +/–. The stats page adds KPR, APR, FKPR, FDPR, CL% (clutch), KMax. Match pages also show round-by-round winners and win method, map veto, a kill matrix (who killed whom), multikills (2K–5K), clutches, and economy buckets (pistol, eco, semi-buy, full-buy win rates). (Column list via the vlrggapi README. The vlr.gg/stats page could not be fetched this session.)
- **No API.** Options are scraping, the open-source `axsddlr/vlrggapi` (Python/FastAPI scraper; its hosted vercel instance is currently down, so self-host; it rate-limits itself to 20/min on heavy routes), PyPI `vlrdevapi`, or HenrikDev's VLR endpoints.
- **Not available:** coordinates, kill timestamps, damage-by-body-part per round.
- **ToS:** there's no stated permission to scrape. Be polite, cache, and attribute **[uncertain]**.

### 3.5 rib.gg, THESPIKE.gg
Both host pro stats pages. rib.gg historically had round-level 2D replays and economy for pro matches. Neither has a documented public API (only third-party scraper wrappers on marketplaces). THESPIKE's 2020 article says its pro stats come from Riot's API, using damage for ADR and hit location for HS%. **[uncertain current status]**

### 3.6 Datasets

| Name | Where | Content | Size / notes |
|---|---|---|---|
| Valorant Champion Tour 2021–2026 Data (ryanluong1) | kaggle.com/datasets/ryanluong1/valorant-champion-tour-2021-2023-data | Per-year folders: `agents/agents_pick_rates.csv`, `agents/maps_stats.csv`, `matches/maps_scores.csv`, `matches/win_loss_methods_round_number.csv` (Tournament, Stage, Match Type, Match Name, Map, Round Number, Team, Method, Outcome), `matches/draft_phase.csv`, `players_stats/players_stats.csv` (25 cols incl. ACS, HS%, Clutch %, K, D, A, FK, FD) | VLR-scraped. Size and license not visible **[uncertain]** |
| VCT 2024 Pacific & EMEA Round Data (David Wang) | ieee-dataport.org | 1,301 rounds: ult availability, loadout values, buy types, round winner, Elo | ~197 KB xlsx/csv, CC BY 4.0, needs an IEEE DataPort login/subscription |
| hassaanshafqat/valo-stats | huggingface.co | Player-profile aggregates (38 cols: rank, K/D, ACS-style, clutches, top 3 agents/weapons with head/body/leg hits) | 14.6 MB, CC0. Appears ranked-player (tracker-style) data. The viewer is broken |
| Riot "VALORANT Data Drop" articles (2023) | playvalorant.com | Official aggregate charts (agent K/D, flash duration, time-to-plant) | Images only, no download |

No large public **ranked, round-level, coordinate-bearing** dataset was found. You'll most likely need to collect your own via HenrikDev.

### 3.7 Replays (.vrf) — new data class [secondary/uncertain]
- Replays launched on PC with Patch 11.06 (Sept 16–17, 2025) and on console with 11.10 (Nov 2025). Supported queues: Competitive, Unrated, Swiftplay, Premier, and custom games if recording is enabled (since 12.00). Not DM/TDM/Spike Rush.
- Replays expire at the next patch or after 21 days. Downloaded files are kept locally until you delete them, and playback only works in the client. You can download eligible friends' matches (12.10, May 2026), but not pros'.
- Riot doesn't publish the format, but OP.GG's replay analysis (beta, patch 13.00+) takes uploaded `.vrf` files and outputs spray/bullet impacts, hit rate, first-bullet accuracy, **reaction time**, counter-strafing, pre-aim angle, movement heatmaps, and trade rates. Open-source `vrfkit` (Rust, decodes to Parquet) and `ValorantReplayInsights` (C#) exist too. Their positions are in Unreal cm and they reuse the same valorant-api minimap constants.
- **Risks:** an undocumented format that can break every patch, no Riot endorsement, and an unclear ToS position.

---

## 4. Derivable vs. not derivable

### Derivable from match API (Riot or HenrikDev)
- K/D/A, KDA, ACS (`score / roundsPlayed`), KPR/DPR/APR
- **ADR** (sum of `damage[].damage` / rounds)
- **HS% / BS% / LS% of hits** (headshots / (head+body+leg)), per weapon only approximately (weapon from `economy.weapon` or `finishingDamage.damageItem`)
- Damage per hit (≈ weapon/armor proxy)
- **First blood / first death** (min `timeSinceRoundStartMillis` per round), entry success rate
- **Time-to-first-kill, kill timing distributions**, round tempo, time to plant/defuse
- **Trades:** a kill on the killer within N s (commonly 3–5 s) by a teammate of the victim → trade rate, refrag time
- **KAST** (Kill/Assist/Survived/Traded per round)
- **Multi-kills, clutches** (1vX reconstructed from kill order and alive counts)
- **Assist networks** (who assists whom): coordination graph
- **Positional snapshots at each kill:** killer–victim distance, teammate spacing / nearest-teammate distance, site presence, heatmaps of deaths and kills, facing direction (`viewRadians`)
- Plant site preferences and post-plant positions
- Economy: buy type (eco/force/full), loadout differential vs round outcome
- Utility usage counts per round/match (`abilityCasts`), usage before first kill (approximate, no timestamps)
- Party/premade effects (`partyId`)
- HenrikDev extras: AFK rounds, friendly fire, rounds in spawn

### NOT derivable (from any official/unofficial API)
- **Shots fired / misses → true accuracy %** (no shots-fired field anywhere; Overwolf events also lack it)
- **Reaction time** (no time-to-damage after enemy becomes visible; no visibility events)
- Crosshair placement / per-bullet data / spray patterns
- Damage **timestamps** (damage is aggregated per round, not per hit; only kills are timed)
- Continuous movement/tick data (positions only at kill/plant/defuse instants)
- Ability **positions**/targets, flash hits, smoke placement, util damage breakdown (only `finishingDamage` on kills)
- Comms/voice, pings
- Hidden MMR (forbidden by policy)
- Elevation (no z coordinate)

→ The dashboard should **relabel "accuracy" as hit-location distribution plus damage efficiency**, and **"reaction time" as a proxy** (e.g., duel-resolution time between consecutive kill timestamps, or time from round start to first engagement). The replay route (`.vrf`) is the only way to get real values, and it's risky.

---

## 5. Map coordinate conversion (valorant-api.com)

`GET https://valorant-api.com/v1/maps` (fetched 2026-11-30) [verified]. Map object fields: `uuid, displayName, narrativeDescription, tacticalDescription, coordinates, displayIcon (minimap image), listViewIcon, listViewIconTall, splash, backgroundImage, stylizedBackgroundImage, premierBackgroundImage, assetPath, mapUrl, xMultiplier, yMultiplier, xScalarToAdd, yScalarToAdd, callouts[]`. Callouts have `regionName, superRegionName (A/B/Mid...), superRegion, location{x,y,z}`, which is useful for labeling zones like "A Main".

Join key: Riot `matchInfo.mapId` == valorant-api `mapUrl` (e.g. `/Game/Maps/Ascent/Ascent`). HenrikDev gives `map.id` (uuid) and `name`.

**Conversion (community-standard convention; note the axis swap) [uncertain, verify with a test plot]:**
```
u = game_y * xMultiplier + xScalarToAdd   # normalized 0..1 horizontal
v = game_x * yMultiplier + yScalarToAdd   # normalized 0..1 vertical
px = u * image_width ; py = v * image_height   # displayIcon is ~1024x1024
```
Some maps' art doesn't line up perfectly and may need per-map rotation or flip (ValorantReplayInsights reports calibrating for this).

Current constants (non-zero maps):

| Map (mapUrl codename) | xMult | yMult | xScalarToAdd | yScalarToAdd |
|---|---|---|---|---|
| Ascent (Ascent) | 7.0e-05 | -7.0e-05 | 0.813895 | 0.573242 |
| Split (Bonsai) | 7.8e-05 | -7.8e-05 | 0.842188 | 0.697578 |
| Fracture (Canyon) | 7.8e-05 | -7.8e-05 | 0.556952 | 1.155886 |
| Bind (Duality) | 5.9e-05 | -5.9e-05 | 0.576941 | 0.967566 |
| Breeze (Foxtrot) | 7.0e-05 | -7.0e-05 | 0.465123 | 0.833078 |
| Abyss (Infinity) | 8.1e-05 | -8.1e-05 | 0.5 | 0.5 |
| Lotus (Jam) | 7.2e-05 | -7.2e-05 | 0.454789 | 0.917752 |
| Sunset (Juliett) | 7.8e-05 | -7.8e-05 | 0.5 | 0.515625 |
| Pearl (Pitt) | 7.8e-05 | -7.8e-05 | 0.480469 | 0.916016 |
| Summit (Plummet) | 7.5e-05 | -7.5e-05 | 0.047401 | 0.978891 |
| Icebox (Port) | 7.2e-05 | -7.2e-05 | 0.460214 | 0.304687 |
| Corrode (Rook) | 7.0e-05 | -7.0e-05 | 0.526158 | 0.5 |
| Haven (Triad) | 7.5e-05 | -7.5e-05 | 1.09345 | 0.642728 |

TDM/Skirmish/Range maps have zeros (no transform). Fetch the values at runtime and cache them, since they can change with map reworks.

---

## 6. Source comparison table

| Source | Access | Key fields | Limits | ToS / licensing concerns |
|---|---|---|---|---|
| Riot VAL-MATCH-V1 | Production key only + RSO opt-in. No personal keys | Full MatchDto (kills w/ timestamps, positions, view angle, damage hits, economy, plant/defuse) | ~500/10 s and 30k/10 min app-level (generic, unconfirmed); method limits unknown | Must be a public, registered product. No personal-only apps. Opt-in required to display player data |
| Riot VAL-CONTENT / RANKED / STATUS | Production key | ID→name lookups, Immortal+ leaderboard | same | Leaderboards OK without opt-in |
| HenrikDev API | Free key via dashboard/Discord | v4 match = Riot-equivalent + per-player hit totals, behavior, VLR endpoints | 30/min basic, 90/min advanced, 1 + upstream cost per call | Unofficial, not Riot-endorsed. Requires user consent. No big analytics |
| valorant-api.com | No key | Static assets: maps (+ coord constants, callouts), agents, weapons | none published | Community project. Assets are Riot IP |
| VLR.gg | Scrape / vlrggapi / HenrikDev VLR endpoints | Pro: Rating, ACS, KAST, ADR, HS%, FK/FD, rounds, economy buckets, kill matrix | self-imposed (cache) | No scraping permission stated |
| rib.gg / THESPIKE | Website only | Pro stats (rib: round/economy detail) | n/a | No public API |
| tracker.gg / blitz / op.gg | Website (RSO apps) | Player profiles | n/a | No public data API. Scraping disallowed |
| Replays (.vrf) | Local files from the client; parsers: OP.GG upload, vrfkit | Positions over time, shots, hit rate, reaction time | Expire next patch / 21 d | Undocumented format, unclear ToS |
| Kaggle VCT 2021–2026 | Download | Pro aggregates, round win methods, drafts | static | License not confirmed |
| IEEE DataPort VCT 2024 | Login/subscription | 1,301 rounds, econ + ults | static | CC BY 4.0 |

---

## 7. Recommendations for the build team (data layer)
1. Build the ingestion layer against a **Riot-shaped internal schema** (Section 2.2) with an adapter for HenrikDev v4. That way an eventual production key is a drop-in swap.
2. Prototype on HenrikDev with the user's own matches, cache the raw JSON to disk (Parquet after flattening), and respect 30 req/min.
3. Flatten into Pandas tables: `matches`, `players`, `rounds`, `kills` (with exploded `player_locations` → `kill_positions`), `damage_events`, `economy`.
4. Be honest in the UI: show "HS% of hits" rather than "accuracy," and label reaction-time metrics as proxies unless replay parsing is added.
5. Treat `.vrf` replay parsing as an optional, experimental stretch goal.

---

## 8. Sources
- Riot API OpenAPI spec mirror (VALORANT DTOs): https://raw.githubusercontent.com/MingweiSamuel/riotapi-schema/gh-pages/openapi-3.0.0.json
- Riot dev portal API index: https://developer.riotgames.com/apis#val-match-v1
- Riot VALORANT docs (policy, RSO, personal keys): https://developer.riotgames.com/docs/valorant
- Riot VALORANT Developer API Policy: https://support-developer.riotgames.com/hc/en-us/articles/22698769097107-VALORANT
- Riot VALORANT API launch post (2020): https://www.riotgames.com/en/DevRel/valorant-api-launch
- Riot DevRel issue on personal keys: https://github.com/RiotGames/developer-relations/issues/560
- Riot game memory access change (2026): https://support.riotgames.com/de-de/riot/performance/game-memory-access-removed-for-third-party-apps
- Rate-limit profile (secondary): https://apis.io/rate-limits/riot-games/riot-games-rate-limits/
- HenrikDev docs index: https://docs.henrikdev.xyz/llms.txt
- HenrikDev v4 match details: https://docs.henrikdev.xyz/api-reference/valorant/get-match-details-v4.md
- HenrikDev v4 matches by puuid: https://docs.henrikdev.xyz/api-reference/valorant/get-matches-by-puuid-v4.md
- HenrikDev v4 changes: https://docs.henrikdev.xyz/valorant/changes/v4.0.0
- HenrikDev rate limiting: https://docs.henrikdev.xyz/general/rate-limiting
- HenrikDev auth: https://docs.henrikdev.xyz/general/auth.md
- HenrikDev stored matches: https://docs.henrikdev.xyz/valorant/guides/stored-matches.md
- HenrikDev GitHub README (key tiers, rules): https://github.com/Henrik-3/unofficial-valorant-api
- valorant-api.com maps: https://valorant-api.com/v1/maps (docs: https://dash.valorant-api.com/endpoints/maps; failed to render)
- Minimap plotting write-up: https://gist.github.com/faheem-s27/3f527cd2dbf88cfadd7bdb649092ccfa
- ValorantReplayInsights (.vrf, calibration): https://github.com/declare77/ValorantReplayInsights
- OP.GG replay analysis: https://op.gg/valorant/replay
- Replay system status: https://turbosmurfs.gg/article/valorant-replay-system ; https://dotesports.com/valorant/news/valorant-replay-system
- Overwolf shots-fired request: https://discuss.developers.overwolf.com/t/valorant-events-for-all-shots-fired-not-just-hits-and-headshots/662
- THESPIKE on Riot API stats: https://www.thespike.gg/valorant/news/the-fruitfulness-of-riot-api-part-1/387
- Riot 2022 ban warning coverage: https://www.gamespark.jp/article/2022/06/25/119806.html
- Third-party ecosystem gist (2022): https://gist.github.com/giorgi-o/e0fc2f6160a5fd43f05be8567ad6fdd7
- vlrggapi: https://github.com/axsddlr/vlrggapi ; vlrdevapi: https://vlrdevapi.readthedocs.io/
- Kaggle VCT dataset: https://www.kaggle.com/datasets/ryanluong1/valorant-champion-tour-2021-2023-data (columns via https://m1ke-dev.github.io/project1)
- IEEE DataPort VCT 2024 round data: https://ieee-dataport.org/documents/valorant-champions-tour-2024-pacific-and-emea-round-data
- HF valo-stats: https://huggingface.co/datasets/hassaanshafqat/valo-stats
- Riot Data Drop VCT 2023: https://playvalorant.com/en-us/news/dev/valorant-data-drop-vct-2023/
- Not fetched (server error): https://www.vlr.gg/stats
