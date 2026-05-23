from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

PANEL = ["GTM", "HND", "SLV", "MEX", "NIC", "DOM", "JAM", "COL", "BRA", "PRY"]

CPI_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?"
    "id=CPIAUCSL&cosd=2004-01-01&coed=2026-04-01"
)
WDI_URL = (
    "https://api.worldbank.org/v2/country/"
    + ";".join(PANEL)
    + "/indicator/BX.TRF.PWKR.CD.DT?format=json&per_page=2000&date=2005:2024"
)
CBP_URL = (
    "https://www.cbp.gov/sites/default/files/2026-05/"
    "nationwide-encounters-fy23-fy26-apr-aor.csv"
)
UCDP_HIST_URL = "https://ucdp.uu.se/downloads/ged/ged251-csv.zip"
UCDP_CAND_URL = "https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_01_26_03.csv"


EXTRACTION_CATALOG = [
    {
        "file": "us_cpi_fred.csv",
        "source": "FRED CPIAUCSL",
        "url": CPI_URL,
        "extraction": "Direct CSV download",
    },
    {
        "file": "wdi_remittances_annual.csv",
        "source": "World Bank WDI BX.TRF.PWKR.CD.DT",
        "url": WDI_URL,
        "extraction": "World Bank API JSON parsed to annual country table",
    },
    {
        "file": "cbp_encounters.csv",
        "source": "U.S. CBP Nationwide Encounters",
        "url": CBP_URL,
        "extraction": "Direct CSV download",
    },
    {
        "file": "ucdp_events.csv",
        "source": "UCDP GED + Candidate GED",
        "url": f"{UCDP_HIST_URL} | {UCDP_CAND_URL}",
        "extraction": "Download ZIP+CSV, aggregate monthly events and deaths by country",
    },
    {
        "file": "gtm_banguat_remittances.csv",
        "source": "BANGUAT",
        "url": "https://banguat.gob.gt/sites/default/files/banguat/estaeco/remesas/remfam2002_2026.xlsx",
        "extraction": "Central bank XLSX parsed and reshaped to monthly",
    },
    {
        "file": "hnd_bch_remittances.csv",
        "source": "BCH",
        "url": "https://www.bch.hn/operativos/INTL/Series%20pblicas/Remesas%20Familiares%20por%20Pa%C3%ADs.xlsx",
        "extraction": "Central bank XLSX parsed from Date + Total column",
    },
    {
        "file": "slv_bcr_remittances.csv",
        "source": "BCR El Salvador",
        "url": "https://estadisticas.bcr.gob.sv/serie/ingresos-mensuales-de-remesas-familiares",
        "extraction": "Livewire endpoint extraction",
    },
    {
        "file": "nic_bcn_remittances.csv",
        "source": "BCN Nicaragua",
        "url": "https://www.bcn.gob.ni/sites/default/files/estadisticas/siec/datos/remesas.xls",
        "extraction": "Central bank XLS reshaped from year-month matrix",
    },
    {
        "file": "jam_boj_remittances.csv",
        "source": "Bank of Jamaica",
        "url": "https://boj.org.jm/wp-content/uploads/2020/09/ES.RMT.00.xls",
        "extraction": "XLS sheet ES.RMT.00C parsed to monthly inflows",
    },
    {
        "file": "dom_bcrd_remittances.csv",
        "source": "BCRD",
        "url": "https://cdn.bancentral.gov.do/documents/estadisticas/sector-externo/documents/Remesas_6.xlsx",
        "extraction": "Central bank XLSX year-month matrix reshaped",
    },
    {
        "file": "mex_banxico_remittances.csv",
        "source": "BANXICO SIE CE81/SE27803",
        "url": "https://www.banxico.org.mx/SieInternet/consultarDirectorioInternetAction.do",
        "extraction": "Session-based CSV export from SIE endpoint",
    },
    {
        "file": "col_banrep_remittances.csv",
        "source": "BanRep DSBB",
        "url": "https://www.banrep.gov.co/estad/dsbb/remesas_mensuales.xls",
        "extraction": "Legacy DSBB XLS parsed by month token",
    },
    {
        "file": "bra_bcb_remittances.csv",
        "source": "BCB SGS 22730",
        "url": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.22730/dados?formato=json",
        "extraction": "Direct JSON API parsed to monthly values",
    },
    {
        "file": "pry_bcp_remittances.csv",
        "source": "BCP Paraguay",
        "url": "https://www.bcp.gov.py/",
        "extraction": "Cloudflare-protected XLSX extraction (curl-cffi path in qmd)",
    },
    {
        "file": "google_trends_migration.csv",
        "source": "Google Trends via pytrends",
        "url": "https://trends.google.com/",
        "extraction": "Keyword-level pulls by geo with retry/cooldown logic",
    },
]


def source_catalog() -> pd.DataFrame:
    return pd.DataFrame(EXTRACTION_CATALOG)


def _http_get(url: str, timeout: int = 60) -> requests.Response:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; notebook-extract/1.0)"}
    return requests.get(url, timeout=timeout, headers=headers)


def download_core_public_files(data_dir: str = "Data", overwrite: bool = False) -> None:
    """Download files with stable public endpoints and no interactive flow."""
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)

    cpi_path = data_path / "us_cpi_fred.csv"
    if overwrite or not cpi_path.exists():
        cpi_resp = _http_get(CPI_URL)
        cpi_resp.raise_for_status()
        cpi_path.write_bytes(cpi_resp.content)

    wdi_path = data_path / "wdi_remittances_annual.csv"
    if overwrite or not wdi_path.exists():
        wdi_resp = _http_get(WDI_URL)
        wdi_resp.raise_for_status()
        payload = wdi_resp.json()[1]
        wdi = pd.DataFrame(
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
        wdi.to_csv(wdi_path, index=False)

    cbp_path = data_path / "cbp_encounters.csv"
    if overwrite or not cbp_path.exists():
        cbp_resp = _http_get(CBP_URL)
        cbp_resp.raise_for_status()
        cbp_path.write_bytes(cbp_resp.content)

    ucdp_path = data_path / "ucdp_events.csv"
    if overwrite or not ucdp_path.exists():
        cols = ["country", "date_start", "best"]
        hist_resp = _http_get(UCDP_HIST_URL, timeout=120)
        hist_resp.raise_for_status()
        with ZipFile(BytesIO(hist_resp.content)) as zf:
            with zf.open(zf.namelist()[0]) as fh:
                hist = pd.read_csv(fh, usecols=cols, low_memory=False)

        cand_resp = _http_get(UCDP_CAND_URL, timeout=120)
        cand_resp.raise_for_status()
        cand = pd.read_csv(BytesIO(cand_resp.content), usecols=cols, low_memory=False)

        iso_map = {
            "Guatemala": "GTM",
            "Honduras": "HND",
            "El Salvador": "SLV",
            "Mexico": "MEX",
            "Nicaragua": "NIC",
            "Dominican Republic": "DOM",
            "Jamaica": "JAM",
            "Colombia": "COL",
            "Paraguay": "PRY",
            "Brazil": "BRA",
        }
        ucdp = pd.concat([hist, cand], ignore_index=True)
        ucdp["isocode"] = ucdp["country"].map(iso_map)
        ucdp = ucdp.dropna(subset=["isocode"])
        ucdp["period"] = pd.to_datetime(ucdp["date_start"]).dt.strftime("%Y-%m")
        out = (
            ucdp.groupby(["isocode", "period"], as_index=False)
            .agg(events=("best", "size"), deaths=("best", "sum"))
            .sort_values(["isocode", "period"])
        )
        out.to_csv(ucdp_path, index=False)


def required_files() -> list[str]:
    return [entry["file"] for entry in EXTRACTION_CATALOG]


def missing_files(data_dir: str = "Data") -> list[str]:
    data_path = Path(data_dir)
    return [name for name in required_files() if not (data_path / name).exists()]
