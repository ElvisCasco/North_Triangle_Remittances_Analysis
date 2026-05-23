"""Migration-flow extractors: CBP encounters and Google Trends keywords."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from remittances.catalog import CBP_URL
from remittances.constants import END, START
from remittances.http import http_get

TRENDS_GEO = {
    "GTM": "GT", "HND": "HN", "SLV": "SV", "MEX": "MX", "NIC": "NI", "DOM": "DO",
    "JAM": "JM", "HTI": "HT", "ECU": "EC", "COL": "CO", "PER": "PE", "BOL": "BO",
    "VEN": "VE", "CUB": "",
    "CRI": "CR", "PAN": "PA", "URY": "UY", "PRY": "PY", "BRA": "BR", "CHL": "CL",
    "US": "US",
}

TRENDS_GENERAL = [
    "trabajo en Estados Unidos",
    "frontera",
    "coyote",
    "pollero",
    "caravana",
    "asilo",
    "visa de trabajo",
    "TPS",
    "DACA",
    "parol humanitario",
    "permiso de trabajo",
    "green card",
    "residencia",
    "ciudadanía",
    "USCIS",
    "ICE",
    "Patrulla Fronteriza",
    "migra",
    "deportación",
    "redada",
    "santuario",
    "abogado de inmigración",
]
TRENDS_LOCATION = ["CBP One", "CHNV parole", "Title 42"]


def fetch_cbp(data_dir: Path, overwrite: bool = False) -> Path:
    """CBP Nationwide Encounters CSV (FY23–FY26-Apr at time of writing)."""
    out = data_dir / "cbp_encounters.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(CBP_URL, timeout=90)
    resp.raise_for_status()
    out.write_bytes(resp.content)
    return out


def _patch_pytrends_retry() -> None:
    """pytrends 4.9.2 builds Retry(method_whitelist=...), urllib3>=2 wants allowed_methods."""
    from urllib3.util.retry import Retry

    _orig = Retry.__init__

    def _patched(self, *args, **kwargs):
        if "method_whitelist" in kwargs:
            kwargs["allowed_methods"] = kwargs.pop("method_whitelist")
        return _orig(self, *args, **kwargs)

    Retry.__init__ = _patched


def fetch_trends(
    data_dir: Path,
    overwrite: bool = False,
    checkpoint_every: int = 8,
    baseline_delay_s: float = 5.0,
) -> Path:
    """Google Trends pulls per (geo, keyword). One file across all geos+keywords.

    Short-circuits when the cached CSV exists. On a cold cache pulls
    ~21 geos x (22 general + 3 location) keywords with retry/cooldown
    against the anonymous-IP rate limit. Checkpoints every
    `checkpoint_every` calls so a 429 mid-run leaves a partial CSV.
    """
    out = data_dir / "google_trends_migration.csv"
    if out.exists() and not overwrite:
        return out

    _patch_pytrends_retry()
    from pytrends.exceptions import TooManyRequestsError
    from pytrends.request import TrendReq

    periods = pd.period_range(START, END, freq="M")
    first_period = str(periods[0])

    plans: list[tuple[str, str, str, str, str]] = []
    for iso, geo in TRENDS_GEO.items():
        for kw in TRENDS_GENERAL:
            plans.append((iso, geo, kw, "general", f"{START}-01 {END}-30"))
        for kw in TRENDS_LOCATION:
            plans.append((iso, geo, kw, "location", f"2020-01-01 {END}-30"))

    pt = TrendReq(hl="es-ES", tz=360, timeout=(15, 40))
    cached = pd.DataFrame(columns=["isocode", "period", "keyword", "value", "bucket"])
    new_rows: list[dict] = []
    for i, (iso, geo, kw, bucket, tf) in enumerate(plans):
        df = None
        for attempt in range(4):
            try:
                pt.build_payload([kw], timeframe=tf, geo=geo)
                df = pt.interest_over_time()
                break
            except TooManyRequestsError:
                if attempt == 3:
                    raise
                time.sleep(300 * (attempt + 1))
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(8 * (2**attempt))
        if df is None or df.empty or kw not in df.columns:
            new_rows.append(
                {"isocode": iso, "period": first_period, "keyword": kw, "value": 0.0, "bucket": bucket}
            )
        else:
            mser = df[kw].resample("MS").mean()
            for ts, v in mser.items():
                if pd.isna(v):
                    continue
                new_rows.append(
                    {
                        "isocode": iso,
                        "period": ts.strftime("%Y-%m"),
                        "keyword": kw,
                        "value": float(v),
                        "bucket": bucket,
                    }
                )
        if i % checkpoint_every == checkpoint_every - 1:
            pd.concat([cached, pd.DataFrame(new_rows)], ignore_index=True).to_csv(out, index=False)
        time.sleep(baseline_delay_s)

    pd.concat([cached, pd.DataFrame(new_rows)], ignore_index=True).to_csv(out, index=False)
    return out
