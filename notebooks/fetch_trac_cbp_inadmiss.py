"""Fetch monthly CBP inadmissibles by country of citizenship from TRAC Reports.

Source: https://tracreports.org/phptools/immigration/cbpinadmiss/
The page is a Vue app that hits two JSON endpoints under the same path:
  - table_json.php?stat=count&dimension=citizenship_dsp&sort=valdesc
      Returns the full ranked list of citizenships with code/label/total.
  - graph.php?stat=count&timescale=fymon&timeunit=number&citizenship_dsp=<code>
      Returns the monthly time series (fymon, number, percent) for that country.

We pull the country list once, then call graph.php per country and stack the
results into a long-format CSV.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://tracreports.org/phptools/immigration/cbpinadmiss"
OUT = Path(__file__).resolve().parents[1] / "Data" / "cbp_inadmiss_monthly.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (research; ecasco1@gmail.com)",
    "Accept": "application/json, text/plain, */*",
    "Referer": f"{BASE}/",
}


def fetch_json(url: str, retries: int = 3, backoff: float = 1.5) -> dict:
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
            last_err = exc
            time.sleep(backoff * (attempt + 1))
    raise RuntimeError(f"failed after {retries} retries: {url} ({last_err})")


def main() -> int:
    countries_url = (
        f"{BASE}/table_json.php?stat=count&dimension=citizenship_dsp&sort=valdesc"
    )
    countries = fetch_json(countries_url)["data"]
    print(f"countries returned: {len(countries)}", file=sys.stderr)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["fymon", "country_code", "country", "count", "percent"])

        for i, row in enumerate(countries, 1):
            code = row["code"]
            label = row["label"]
            graph_url = (
                f"{BASE}/graph.php?stat=count&timescale=fymon&timeunit=number"
                f"&citizenship_dsp={code}"
            )
            try:
                payload = fetch_json(graph_url)
            except RuntimeError as exc:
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
