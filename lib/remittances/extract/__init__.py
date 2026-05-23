from __future__ import annotations

from pathlib import Path

from remittances.catalog import EXTRACTION_CATALOG
from remittances.extract.conflict import fetch_ucdp
from remittances.extract.labor import fetch_us_labor
from remittances.extract.macro import (
    fetch_cpi,
    fetch_wdi_remittances,
    fetch_wdi_remittances_gdp,
)
from remittances.extract.migration import fetch_cbp, fetch_trends
from remittances.extract.policy import build_us_policy_regimes
from remittances.extract.remittances import (
    COUNTRY_FETCHERS,
    fetch_bra_bcb,
    fetch_col_banrep,
    fetch_dom_bcrd,
    fetch_gtm_banguat,
    fetch_hnd_bch,
    fetch_jam_boj,
    fetch_mex_banxico,
    fetch_nic_bcn,
    fetch_pry_bcp,
    fetch_slv_bcr,
)

PIPELINE = [
    ("us_cpi_fred.csv", fetch_cpi),
    ("wdi_remittances_annual.csv", fetch_wdi_remittances),
    ("wdi_remittances_gdp_annual.csv", fetch_wdi_remittances_gdp),
    ("gtm_banguat_remittances.csv", fetch_gtm_banguat),
    ("hnd_bch_remittances.csv", fetch_hnd_bch),
    ("slv_bcr_remittances.csv", fetch_slv_bcr),
    ("nic_bcn_remittances.csv", fetch_nic_bcn),
    ("jam_boj_remittances.csv", fetch_jam_boj),
    ("dom_bcrd_remittances.csv", fetch_dom_bcrd),
    ("mex_banxico_remittances.csv", fetch_mex_banxico),
    ("col_banrep_remittances.csv", fetch_col_banrep),
    ("bra_bcb_remittances.csv", fetch_bra_bcb),
    ("pry_bcp_remittances.csv", fetch_pry_bcp),
    ("cbp_encounters.csv", fetch_cbp),
    ("google_trends_migration.csv", fetch_trends),
    ("ucdp_events.csv", fetch_ucdp),
    ("us_labor_market.csv", fetch_us_labor),
    ("us_policy_regimes.csv", build_us_policy_regimes),
]


def required_files() -> list[str]:
    return [entry["file"] for entry in EXTRACTION_CATALOG]


def missing_files(data_dir: str | Path = "Data") -> list[str]:
    data_path = Path(data_dir)
    return [name for name in required_files() if not (data_path / name).exists()]


def download_all(
    data_dir: str | Path = "Data",
    overwrite: bool = False,
    skip: tuple[str, ...] = (),
    verbose: bool = True,
) -> dict[str, str]:
    """Run every extractor in order. Each is a no-op if its CSV already exists.

    `skip` is a tuple of filenames to leave alone (useful when you have a
    cached copy of a slow/fragile pull like Google Trends and don't want to
    risk a refresh).
    """
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)
    statuses: dict[str, str] = {}
    for filename, fn in PIPELINE:
        target = data_path / filename
        if filename in skip:
            statuses[filename] = "skipped"
            if verbose:
                print(f"[skip]   {filename}")
            continue
        existed = target.exists()
        if existed and not overwrite:
            statuses[filename] = "cached"
            if verbose:
                print(f"[cache]  {filename}")
            continue
        try:
            fn(data_path, overwrite=overwrite)
            statuses[filename] = "refreshed" if existed else "downloaded"
            if verbose:
                print(f"[{'refresh' if existed else 'fetch '}] {filename}")
        except Exception as exc:
            statuses[filename] = f"error: {exc!r}"
            if verbose:
                print(f"[error]  {filename} — {exc!r}")
    return statuses


__all__ = [
    "COUNTRY_FETCHERS",
    "PIPELINE",
    "build_us_policy_regimes",
    "download_all",
    "fetch_bra_bcb",
    "fetch_cbp",
    "fetch_col_banrep",
    "fetch_cpi",
    "fetch_dom_bcrd",
    "fetch_gtm_banguat",
    "fetch_hnd_bch",
    "fetch_jam_boj",
    "fetch_mex_banxico",
    "fetch_nic_bcn",
    "fetch_pry_bcp",
    "fetch_slv_bcr",
    "fetch_trends",
    "fetch_ucdp",
    "fetch_us_labor",
    "fetch_wdi_remittances",
    "fetch_wdi_remittances_gdp",
    "missing_files",
    "required_files",
]
