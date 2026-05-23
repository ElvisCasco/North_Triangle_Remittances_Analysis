from __future__ import annotations

import pandas as pd

from remittances.constants import END, LAC_ALL, PANEL, START

CPI_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?"
    "id=CPIAUCSL&cosd=1990-01-01&coed=2026-04-01"
)
WDI_URL = (
    "https://api.worldbank.org/v2/country/"
    + ";".join(PANEL)
    + "/indicator/BX.TRF.PWKR.CD.DT?format=json&per_page=2000&date=1990:2024"
)
WDI_GDP_URL = (
    "https://api.worldbank.org/v2/country/"
    + ";".join(LAC_ALL)
    + "/indicator/BX.TRF.PWKR.DT.GD.ZS?format=json&per_page=2000&date=1990:2024"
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
        "file": "wdi_remittances_gdp_annual.csv",
        "source": "World Bank WDI BX.TRF.PWKR.DT.GD.ZS (broader LAC list)",
        "url": WDI_GDP_URL,
        "extraction": "Annual remittances received as % of GDP for 22 LAC countries (scope-selection driver)",
    },
    {
        "file": "gtm_banguat_remittances.csv",
        "source": "BANGUAT",
        "url": "https://banguat.gob.gt/sites/default/files/banguat/estaeco/remesas/remfam2002_2026.xlsx",
        "extraction": "Central bank XLSX reshaped from year columns / month rows",
    },
    {
        "file": "hnd_bch_remittances.csv",
        "source": "BCH Balanza Cambiaria",
        "url": (
            "https://www.bch.hn/operativos/INTL/_layouts/15/download.aspx?"
            "UniqueId=%7B0CD27943-0A08-41C0-A8EE-0F9E62B55986%7D"
        ),
        "extraction": "SharePoint XLSX, sheet SerieMensual_2003_2026 row 43 (thousands USD), 2003-",
    },
    {
        "file": "slv_bcr_remittances.csv",
        "source": "BCR El Salvador",
        "url": "https://estadisticas.bcr.gob.sv/serie/ingresos-mensuales-de-remesas-familiares",
        "extraction": "Livewire endpoint extraction (CSRF + filtrar POST)",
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
        "extraction": "Cloudflare-protected XLSX via curl_cffi (chrome120 impersonation)",
    },
    {
        "file": "cbp_encounters.csv",
        "source": "U.S. CBP Nationwide Encounters",
        "url": CBP_URL,
        "extraction": "Direct CSV download",
    },
    {
        "file": "cbp_inadmiss_monthly.csv",
        "source": "U.S. CBP Inadmissibility by country (rejected at port of entry)",
        "url": "(manual download from CBP — file provided directly, no auto-fetch)",
        "extraction": "Country-level monthly counts of inadmissible aliens. 2011-10 to present; covers all 5 panel countries plus JAM",
    },
    {
        "file": "google_trends_migration.csv",
        "source": "Google Trends via pytrends",
        "url": "https://trends.google.com/",
        "extraction": "Keyword-level pulls per (geo, keyword) with retry/cooldown logic",
    },
    {
        "file": "ucdp_events.csv",
        "source": "UCDP GED + Candidate GED",
        "url": f"{UCDP_HIST_URL} | {UCDP_CAND_URL}",
        "extraction": "Download ZIP+CSV, aggregate monthly events and deaths by country",
    },
    {
        "file": "us_labor_market.csv",
        "source": "BLS via FRED (LNS14000009, LNU04032231, LNU04032236)",
        "url": (
            "https://fred.stlouisfed.org/graph/fredgraph.csv?"
            "id=LNS14000009,LNU04032231,LNU04032236"
        ),
        "extraction": "Single multi-series FRED CSV: Hispanic UE + Construction UE + Leisure UE",
    },
    {
        "file": "us_policy_regimes.csv",
        "source": "Synthetic regime dummies (Title 42 / CHNV / 2025 enforcement)",
        "url": "(generated locally from known policy start/end dates)",
        "extraction": "Monthly step indicators over the panel period",
    },
]


def source_catalog() -> pd.DataFrame:
    return pd.DataFrame(EXTRACTION_CATALOG)


__all__ = [
    "CBP_URL",
    "CPI_URL",
    "END",
    "EXTRACTION_CATALOG",
    "PANEL",
    "START",
    "UCDP_CAND_URL",
    "UCDP_HIST_URL",
    "WDI_GDP_URL",
    "WDI_URL",
    "source_catalog",
]
