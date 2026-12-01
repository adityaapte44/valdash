"""Command line: valdash {synth,fetch,report,export,dashboard}"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main(argv=None):
    p = argparse.ArgumentParser(prog="valdash", description="VALORANT match performance analytics (Pandas).")
    p.add_argument("--data", default="data", help="data folder (default: data)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("synth", help="generate synthetic matches with planted traits")
    s.add_argument("--matches", type=int, default=40)
    s.add_argument("--seed", type=int, default=7)

    f = sub.add_parser("fetch", help="download your matches from HenrikDev (needs HENRIKDEV_API_KEY)")
    f.add_argument("riot_id", help="Name#TAG")
    f.add_argument("--region", default="na", choices=["na", "eu", "ap", "kr", "latam", "br"])
    f.add_argument("--platform", default="pc", choices=["pc", "console"])
    f.add_argument("--count", type=int, default=20)
    f.add_argument("--mode", default="competitive")
    f.add_argument("--rate", type=int, default=30, help="requests per minute for your key tier (default 30)")

    r = sub.add_parser("report", help="write a static HTML report")
    r.add_argument("--out", default="site/index.html")
    r.add_argument("--trade-window", type=int, default=5000)
    r.add_argument("--inline-js", action="store_true",
                   help="embed plotly.js (~4.5 MB) so the report works offline; default loads it from a CDN")

    e = sub.add_parser("export", help="write dashboard datasets as JSON")
    e.add_argument("--out", default="out")
    e.add_argument("--trade-window", type=int, default=5000)

    sub.add_parser("dashboard", help="launch the Streamlit dashboard")
    a = p.parse_args(argv)

    if a.cmd == "synth":
        from .synth import generate
        generate(a.data, n_matches=a.matches, seed=a.seed)
        print(f"Wrote {a.matches} synthetic matches to {a.data}/raw")
    elif a.cmd == "fetch":
        from .fetch import Client, HenrikError, fetch
        if "#" not in a.riot_id:
            p.error("riot_id must look like Name#TAG")
        name, tag = a.riot_id.rsplit("#", 1)
        try:
            out = fetch(name, tag, a.region, a.platform, a.count, a.mode, a.data, Client(per_minute=a.rate))
        except HenrikError as err:
            sys.exit(f"error: {err}")
        print(f"Saved {out['saved']} new matches ({out['already_had']} already cached).")
    elif a.cmd == "report":
        from .pipeline import build
        from .report import render
        print(f"Wrote {render(build(a.data, trade_window_ms=a.trade_window), a.out, inline_js=a.inline_js)}")
    elif a.cmd == "export":
        from .export import run
        print(run(a.data, a.out, trade_window_ms=a.trade_window))
    elif a.cmd == "dashboard":
        app = Path(__file__).resolve().parent.parent / "app.py"
        sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)]))


if __name__ == "__main__":
    main()
