from __future__ import annotations

from pathlib import Path

import pandas as pd

from remittances.catalog import CPI_URL, WDI_GDP_URL, WDI_URL
from remittances.http import http_get


def fetch_cpi(data_dir: Path, overwrite: bool = False) -> Path:
    """FRED CPIAUCSL monthly index. Direct CSV download, no key required."""
    out = data_dir / "us_cpi_fred.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(CPI_URL, timeout=60)
    resp.raise_for_status()
    out.write_bytes(resp.content)
    return out


def fetch_wdi_remittances(data_dir: Path, overwrite: bool = False) -> Path:
    """World Bank WDI BX.TRF.PWKR.CD.DT — annual personal remittances received (USD)."""
    out = data_dir / "wdi_remittances_annual.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(WDI_URL, timeout=60)
    resp.raise_for_status()
    payload = resp.json()[1]
    df = pd.DataFrame(
        [
            {
                "isocode": rec["countryiso3code"],
                "year": int(rec["date"]),
                "remittances_usd": rec["value"],
            }
            for rec in payload
            if rec["value"] is not None
        ]
    ).sort_values(["isocode", "year"])
    df.to_csv(out, index=False)
    return out


def fetch_wdi_remittances_gdp(data_dir: Path, overwrite: bool = False) -> Path:
    """WDI BX.TRF.PWKR.DT.GD.ZS — annual personal remittances received as % of GDP.

    Pulled for the broader LAC list (22 countries) so the panel-selection rule
    (e.g. dependence > 10%) can be defended cross-sectionally rather than
    against the already-narrowed panel.
    """
    out = data_dir / "wdi_remittances_gdp_annual.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(WDI_GDP_URL, timeout=60)
    resp.raise_for_status()
    payload = resp.json()[1]
    df = pd.DataFrame(
        [
            {
                "isocode": rec["countryiso3code"],
                "year": int(rec["date"]),
                "rem_gdp_pct": rec["value"],
            }
            for rec in payload
            if rec["value"] is not None
        ]
    ).sort_values(["isocode", "year"])
    df.to_csv(out, index=False)
    return out
