"""Download your own matches from the unofficial HenrikDev API (v4).

Each user brings their own free key (https://api.henrikdev.xyz/dashboard, via their
Discord) in the HENRIKDEV_API_KEY environment variable. HenrikDev is not endorsed by
Riot and its README asks that it not be used for large analytics projects: this tool
is meant for your own match history. Raw responses are cached in data/raw/ and never
re-downloaded.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://api.henrikdev.xyz"
USER_AGENT = "valdash (github.com; personal match analytics)"


class HenrikError(RuntimeError):
    pass


class Client:
    def __init__(self, key: str | None = None, per_minute: int = 30):
        self.key = key or os.environ.get("HENRIKDEV_API_KEY")
        if not self.key:
            raise HenrikError("Set HENRIKDEV_API_KEY (free key from https://api.henrikdev.xyz/dashboard).")
        self.min_gap = 60.0 / per_minute + 0.05
        self._last = 0.0

    def get(self, path: str, params: dict | None = None, retries: int = 4) -> dict:
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(retries):
            wait = self.min_gap - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, headers={"Authorization": self.key, "User-Agent": USER_AGENT,
                                                       "Accept": "application/json"})
            self._last = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    reset = e.headers.get("x-ratelimit-reset") or e.headers.get("Retry-After") or "10"
                    time.sleep(min(90, float(reset) + 1))
                    continue
                if e.code in (500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(2 ** attempt * 3)
                    continue
                body = e.read().decode(errors="replace")[:300]
                if e.code in (401, 403):
                    raise HenrikError(f"HenrikDev rejected the key ({e.code}). Check HENRIKDEV_API_KEY. {body}")
                if e.code == 404:
                    raise HenrikError(f"Not found (404): check name#tag and region. {body}")
                raise HenrikError(f"HTTP {e.code} for {path}: {body}")
            except urllib.error.URLError as e:
                if attempt < retries - 1:
                    time.sleep(2 ** attempt * 3)
                    continue
                raise HenrikError(f"Network error: {e.reason}")
        raise HenrikError(f"Gave up on {path} after {retries} attempts (rate limited).")


def fetch(name: str, tag: str, region: str = "na", platform: str = "pc", count: int = 20,
          mode: str = "competitive", data_dir: str | Path = "data", client: Client | None = None,
          log=print) -> dict:
    """Fetch up to `count` recent matches for name#tag. Returns a summary dict."""
    client = client or Client()
    raw = Path(data_dir) / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    have = {p.stem for p in raw.glob("*.json")}
    saved, skipped, start, puuid = 0, 0, 0, None
    enc = lambda s: urllib.parse.quote(s, safe="")  # noqa: E731
    while saved + skipped < count:
        size = min(10, count - saved - skipped)
        resp = client.get(f"/valorant/v4/matches/{region}/{platform}/{enc(name)}/{enc(tag)}",
                          {"mode": mode, "size": size, "start": start})
        batch = resp.get("data") or []
        if not batch:
            break
        for m in batch:
            mid = m.get("metadata", {}).get("match_id")
            if not mid:
                continue
            if puuid is None:
                for p in m.get("players", []):
                    if p.get("name", "").lower() == name.lower() and p.get("tag", "").lower() == tag.lower():
                        puuid = p["puuid"]
            if mid in have:
                skipped += 1
                continue
            if not m.get("rounds") or not m.get("kills"):
                m = client.get(f"/valorant/v4/match/{region}/{mid}").get("data") or m
            (raw / f"{mid}.json").write_text(json.dumps({"status": 200, "data": m}))
            have.add(mid)
            saved += 1
            log(f"saved {mid} ({m.get('metadata', {}).get('map', {}).get('name', '?')})")
        start += len(batch)
        if len(batch) < size:
            break
    if puuid is None:
        raise HenrikError(f"Could not find {name}#{tag} in the returned matches.")
    focus = {"puuid": puuid, "name": name, "tag": tag, "region": region, "platform": platform, "source": "henrikdev"}
    (Path(data_dir) / "focus.json").write_text(json.dumps(focus, indent=1))
    return {"saved": saved, "already_had": skipped, "puuid": puuid}
