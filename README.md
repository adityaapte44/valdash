# valdash: VALORANT match performance analytics

Pandas pipeline and dashboard that measure a VALORANT squad's **accuracy**, **engagement speed** and **team coordination** from match data. It's built on a research pass over Riot's data model, pro analytics tools and the esports literature (see [`SPEC.md`](SPEC.md) and [`research/`](research/)).

- **Your own matches** come from the unofficial HenrikDev API, using your own free key.
- **Synthetic matches** with known ("planted") player traits are built in, so the metrics can be tested against ground truth.
- **Three outputs:** a Streamlit dashboard, a static HTML report (deployable to GitHub Pages), and JSON exports.

## What it can and can't measure

| Family | What you get | Limit |
|---|---|---|
| Accuracy | Head/body/leg share of hits, Wilson CIs, empirical-Bayes "shrunk" HS%, per-weapon HS%, ADR | **No API exposes shots fired**, so this is hit placement, not hits per shot |
| Engagement speed | Opening-duel win %, duel conversion, refrag latency | **Not reaction time.** Damage has no timestamps, and peeker's advantage (≈71–141 ms) swamps the 20–50 ms gaps that decide duels |
| Coordination | KAST, traded/isolated deaths, spacing vs trades, 5v4/4v5, post-plant, retake, clutch, assist network, round timelines | Positions are only recorded at kills, plants and defuses |

On synthetic data, the **model check** shows how well each metric tracks the trait it claims to measure. Isolated-death % (teamplay) and HS% (aim) track strongly. Refrag latency barely tracks reaction time, which is itself a finding.

## Quick start (sample data, no key needed)

```bash
git clone https://github.com/<you>/valdash && cd valdash
pip install -e ".[app]"
valdash synth                         # 40 synthetic matches -> data/raw
valdash dashboard                     # Streamlit app (or: streamlit run app.py)
valdash report --out site/index.html  # static HTML report
```

## Your own matches

1. Get a free key at <https://api.henrikdev.xyz/dashboard> (you have to join their Discord).
2. Then:

```bash
export HENRIKDEV_API_KEY=HDEV-...      # see .env.example
valdash fetch "YourName#TAG" --region na --count 30
valdash dashboard
```

How fetching works:
- Responses are cached in `data/raw/`, so re-running only downloads new matches.
- `data/focus.json` records whose perspective the stats use. Your team is labelled **Focus**, whichever colour you played.
- The **squad** is you plus anyone who queued with you in at least 30% of the matches.
- The basic key allows 30 requests per minute. Use `--rate 90` if you have an advanced key.

**Data use:** HenrikDev is not endorsed by Riot, and its terms discourage large analytics projects. This tool is for analysing your own match history. Don't commit other players' match data: `data/` is git-ignored.

## Demo on GitHub Pages

`.github/workflows/pages.yml` builds a report from synthetic data on every push to `main`. To turn it on, go to **Settings → Pages → Source: GitHub Actions**. CI (`ci.yml`) runs the tests on Python 3.10–3.13.

## Commands

| Command | Does |
|---|---|
| `valdash synth [--matches N --seed S]` | Generate synthetic matches with planted traits |
| `valdash fetch NAME#TAG [--region --count --mode --rate]` | Download your matches from HenrikDev |
| `valdash dashboard` | Launch the Streamlit app (from a source checkout) |
| `valdash report [--out --trade-window]` | Write a single-file HTML report |
| `valdash export [--out --trade-window]` | Write dashboard datasets as JSON |

Global option: `--data DIR` (default `data`).

## Layout

```
valdash/
  synth.py      simulator emitting HenrikDev v4-shaped JSON with planted traits
  fetch.py      HenrikDev client: rate limiting, retries, caching
  normalize.py  nested JSON -> 8 tidy tables; side inference from plants; Focus/Opponent relabelling; revive-tolerant checks
  metrics.py    pure-pandas metrics; TRADE_WINDOW_MS and ISOLATION_RADIUS are the tunable constants
  pipeline.py   one call from raw files to every table (squad detection, roles, per-match trends, model check)
  figures.py    Plotly figures shared by the app and the report
  report.py     static HTML report
  export.py     JSON datasets
  cli.py        `valdash` command
app.py          Streamlit dashboard
tests/          trade logic, KAST, CIs, trait recovery, side inference, revives, missing fields, fetch caching
SPEC.md         metric definitions, benchmarks, sources and caveats
research/       six research reports with source URLs
```

## Known assumptions (check against your first real matches)

- **Attacker vs defender** comes from plants (only attackers plant). The rest follows the swap at round 13 and alternating overtime sides. Ties default to Red attacking first.
- **Weapon for HS% by weapon:** damage records don't name the weapon, so hits are credited to the weapon bought that round.
- **Revives** (Sage, Clove) can make the players-alive count approximate. They're reported as warnings, not errors.
- **Percentiles** compare players against everyone in your sample. With real data, opponents rarely repeat, so the rounds threshold lowers automatically.

## License

MIT
