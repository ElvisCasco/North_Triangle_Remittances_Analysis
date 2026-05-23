"""Fetch monthly Border Patrol apprehensions by country from TRAC Reports.

Source: https://tracreports.org/phptools/immigration/cbparrest/
Coverage: October 2007 through July 2022 (sister of cbpinadmiss).

Endpoints (older tool, mixed HTML/JSON):
  - table.php?stat=titleall&dimension=citizenship_dsp&sort=valdesc
      Returns an HTML <table> listing every citizenship with its TRAC code.
      We scrape the codes out of the tableClick('citizenship_dsp', '<code>') hrefs.
  - graph.php?stat=titleall&timescale=fymon&timeunit=number&citizenship_dsp=<code>
      Returns JSON with the same {timeline:[{fymon,number,percent},...]} shape
      that cbpinadmiss uses.
"""

from __future__ import annotations

import csv
import html as html_lib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://tracreports.org/phptools/immigration/cbparrest"
OUT = Path(__file__).resolve().parents[1] / "Data" / "cbp_arrests_monthly.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (research; ecasco1@gmail.com)",
    "Accept": "*/*",
    "Referer": f"{BASE}/",
}

ROW_RE = re.compile(
    r"tableClick\('citizenship_dsp',\s*'([^']+)'\);?\">([^<]+)</A>", re.IGNORECASE
)


def fetch(url: str, retries: int = 3, backoff: float = 1.5) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
            last_err = exc
            time.sleep(backoff * (attempt + 1))
    raise RuntimeError(f"failed after {retries} retries: {url} ({last_err})")


def parse_countries(html_text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for code, label in ROW_RE.findall(html_text):
        if code in seen:
            continue
        seen.add(code)
        out.append((code, html_lib.unescape(label).strip()))
    return out


def main() -> int:
    countries_url = (
        f"{BASE}/table.php?stat=titleall&dimension=citizenship_dsp&sort=valdesc"
    )
    countries = parse_countries(fetch(countries_url).decode("utf-8"))
    print(f"countries parsed: {len(countries)}", file=sys.stderr)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["fymon", "country_code", "country", "count", "percent"])

        for i, (code, label) in enumerate(countries, 1):
            graph_url = (
                f"{BASE}/graph.php?stat=titleall&timescale=fymon&timeunit=number"
                f"&citizenship_dsp={urllib.request.quote(code)}"
            )
            try:
                payload = json.loads(fetch(graph_url).decode("utf-8"))
            except (RuntimeError, json.JSONDecodeError) as exc:
                print(f"  ! skip {label} ({code}): {exc}", file=sys.stderr)
                continue
            timeline = payload.get("timeline", [])
            for point in timeline:
                writer.writerow(
                    [point["fymon"], code, label, point["number"], point["percent"]]
                )
            print(
                f"[{i:>3}/{len(countries)}] {label!s:<35} rows={len(timeline)}",
                file=sys.stderr,
            )
            time.sleep(0.15)

    print(f"wrote {OUT}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
