"""UCDP GED + Candidate GED — monthly political-violence events and deaths."""

from __future__ import annotations

import io
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from remittances.catalog import UCDP_CAND_URL, UCDP_HIST_URL
from remittances.constants import END, PANEL, START
from remittances.http import http_get

UCDP_ISO = {
    "Guatemala": "GTM",
    "Honduras": "HND",
    "El Salvador": "SLV",
    "Mexico": "MEX",
    "Nicaragua": "NIC",
    "Dominican Republic": "DOM",
    "Jamaica": "JAM",
    "Haiti": "HTI",
    "Ecuador": "ECU",
    "Colombia": "COL",
    "Peru": "PER",
    "Bolivia": "BOL",
    "Venezuela": "VEN",
    "Venezuela (Bolivarian Republic of)": "VEN",
    "Cuba": "CUB",
    "Costa Rica": "CRI",
    "Panama": "PAN",
    "Uruguay": "URY",
    "Paraguay": "PRY",
    "Brazil": "BRA",
    "Chile": "CHL",
}


def fetch_ucdp(data_dir: Path, overwrite: bool = False) -> Path:
    """Aggregate UCDP GED (1989–2024) + Candidate (2025-) to (isocode, period)."""
    out = data_dir / "ucdp_events.csv"
    if out.exists() and not overwrite:
        return out

    cols = ["country", "date_start", "best", "type_of_violence"]
    hist_resp = http_get(UCDP_HIST_URL, timeout=120)
    hist_resp.raise_for_status()
    with ZipFile(io.BytesIO(hist_resp.content)) as zf:
        with zf.open(zf.namelist()[0]) as fh:
            hist = pd.read_csv(fh, usecols=cols, low_memory=False)

    cand_resp = http_get(UCDP_CAND_URL, timeout=120)
    cand_resp.raise_for_status()
    cand = pd.read_csv(io.BytesIO(cand_resp.content), usecols=cols, low_memory=False)

    df = pd.concat([hist, cand], ignore_index=True)
    df["isocode"] = df["country"].map(UCDP_ISO)
    df = df.dropna(subset=["isocode"])
    df["period"] = pd.to_datetime(df["date_start"]).dt.strftime("%Y-%m")

    agg = (
        df.groupby(["isocode", "period"])
        .agg(events=("best", "size"), deaths=("best", "sum"))
        .reset_index()
    )

    periods = pd.period_range(START, END, freq="M")
    full_idx = pd.MultiIndex.from_product(
        [PANEL, [str(p) for p in periods]], names=["isocode", "period"]
    )
    out_df = (
        agg.set_index(["isocode", "period"])
        .reindex(full_idx, fill_value=0)
        .reset_index()
    )
    out_df["events"] = out_df["events"].astype(int)
    out_df["deaths"] = out_df["deaths"].astype(int)
    out_df.to_csv(out, index=False)
    return out
