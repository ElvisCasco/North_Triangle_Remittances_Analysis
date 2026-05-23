"""US labor-market series targeting the Latino migrant earnings environment.

One CSV (`us_labor_market.csv`) with three monthly BLS series fetched via FRED:

- `LNS14000009`  Unemployment Rate, Hispanic or Latino, 16+ (SA)
- `LNU04032231`  Unemployment Rate, Construction industry (NSA)
- `LNU04032236`  Unemployment Rate, Leisure and hospitality (NSA)

Sector series are NSA because BLS only publishes industry UE rates without
seasonal adjustment; downstream features should standardise per-country/month
or take year-on-year differences before use.
"""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from remittances.http import http_get

FRED_SERIES = {
    "LNS14000009": "hispanic_ue",
    "LNU04032231": "construction_ue",
    "LNU04032236": "leisure_ue",
}

FRED_MULTI_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?"
    "id={ids}&cosd=2004-01-01&coed=2026-04-01"
)


def fetch_us_labor(data_dir: Path, overwrite: bool = False) -> Path:
    out = data_dir / "us_labor_market.csv"
    if out.exists() and not overwrite:
        return out
    url = FRED_MULTI_URL.format(ids=",".join(FRED_SERIES))
    resp = http_get(url, timeout=60)
    resp.raise_for_status()
    raw = pd.read_csv(io.BytesIO(resp.content))
    raw = raw.rename(columns={"observation_date": "date", **FRED_SERIES})
    raw["period"] = pd.to_datetime(raw["date"]).dt.strftime("%Y-%m")
    cols = ["period"] + list(FRED_SERIES.values())
    raw[cols].to_csv(out, index=False)
    return out
