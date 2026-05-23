"""Per-country monthly remittance extractors.

Every function takes `(data_dir, overwrite=False)` and is a no-op when the
target CSV already exists. All outputs share the schema
`[isocode, period, rem_usd_m]` with `period` formatted as `YYYY-MM` and
`rem_usd_m` in USD millions.
"""

from __future__ import annotations

import html as _html
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests

from remittances.constants import END
from remittances.http import USER_AGENT, http_get

GTM_URL = (
    "https://banguat.gob.gt/sites/default/files/banguat/"
    "estaeco/remesas/remfam2002_2026.xlsx"
)
HND_URL = (
    "https://www.bch.hn/operativos/INTL/_layouts/15/download.aspx?"
    "UniqueId=%7B0CD27943-0A08-41C0-A8EE-0F9E62B55986%7D"
)
HND_SHEET = "SerieMensual_2003_2026"
HND_YEAR_ROW = 14
HND_MONTH_ROW = 15
HND_REMESAS_ROW = 42
SLV_PAGE = "https://estadisticas.bcr.gob.sv/serie/ingresos-mensuales-de-remesas-familiares"
SLV_RANGES = "https://estadisticas.bcr.gob.sv/api/rangos/64"
SLV_LW = "https://estadisticas.bcr.gob.sv/livewire/message/vista-serie"
SLV_VAR = 7607
NIC_URL = "https://www.bcn.gob.ni/sites/default/files/estadisticas/siec/datos/remesas.xls"
JAM_URL = "https://boj.org.jm/wp-content/uploads/2020/09/ES.RMT.00.xls"
DOM_URL = (
    "https://cdn.bancentral.gov.do/documents/estadisticas/"
    "sector-externo/documents/Remesas_6.xlsx"
)
MEX_PAGE = (
    "https://www.banxico.org.mx/SieInternet/consultarDirectorioInternetAction.do"
)
COL_URL = "https://www.banrep.gov.co/estad/dsbb/remesas_mensuales.xls"
BRA_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.22730/dados?formato=json"
PRY_URL = (
    "https://www.bcp.gov.py/documents/20117/1371102/"
    "Remesas+familiares+%282%29.xlsx/"
    "dcadc2bd-ea89-9eec-d687-6abde06abe34?t=1778265402157"
)

ES_MONTH_FULL = {
    "Enero": 1, "Febrero": 2, "Marzo": 3, "Abril": 4, "Mayo": 5, "Junio": 6,
    "Julio": 7, "Agosto": 8, "Septiembre": 9, "Octubre": 10, "Noviembre": 11, "Diciembre": 12,
}
DOM_MES = ES_MONTH_FULL
COL_MES = {
    "ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AGO": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12,
}
PRY_MES = {
    "Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Ago": 8, "Set": 9, "Sept": 9, "Sep": 9, "Oct": 10, "Nov": 11, "Dic": 12,
}


def _write(out: Path, df: pd.DataFrame, iso: str) -> Path:
    df = df[["period", "rem_usd_m"]].copy()
    df.insert(0, "isocode", iso)
    df.to_csv(out, index=False)
    return out


def fetch_gtm_banguat(data_dir: Path, overwrite: bool = False) -> Path:
    """Banco de Guatemala — Ingreso de Divisas por Remesas Familiares, USD M, 2002-."""
    out = data_dir / "gtm_banguat_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(GTM_URL)
    resp.raise_for_status()
    raw = pd.read_excel(io.BytesIO(resp.content), sheet_name="2002-2026", header=9)
    raw = raw.iloc[:12].rename(columns={raw.columns[0]: "n", raw.columns[1]: "Mes"})
    long = (
        raw.set_index("Mes")
        .drop(columns=["n"])
        .rename_axis("year", axis=1)
        .stack()
        .rename("rem_usd_m")
        .reset_index()
    )
    long["period"] = (
        long["year"].astype(int).astype(str)
        + "-"
        + long["Mes"].map(ES_MONTH_FULL).astype(int).astype(str).str.zfill(2)
    )
    df = long.dropna(subset=["rem_usd_m"]).query("rem_usd_m > 0").sort_values("period")
    return _write(out, df, "GTM")


def fetch_hnd_bch(data_dir: Path, overwrite: bool = False) -> Path:
    """Banco Central de Honduras — Balanza Cambiaria, "Remesas Familiares", USD M.

    Sheet `SerieMensual_2003_2026` is wide-form: row 14 holds the year header
    (every 12 columns starting at col 2), row 15 the month names, row 42 is
    the Remesas Familiares row in thousands of USD. Coverage 2003-01 onward.
    """
    out = data_dir / "hnd_bch_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(HND_URL, timeout=90)
    resp.raise_for_status()
    raw = pd.read_excel(io.BytesIO(resp.content), sheet_name=HND_SHEET, header=None)
    year_row = raw.iloc[HND_YEAR_ROW]
    values_row = raw.iloc[HND_REMESAS_ROW]

    rows: list[dict] = []
    year: int | None = None
    year_start_col: int | None = None
    for col in range(2, raw.shape[1]):
        cell = year_row.iloc[col]
        if pd.notna(cell):
            tok = str(cell).strip().split()[0]
            if tok.isdigit() and 1990 < int(tok) < 2100:
                year = int(tok)
                year_start_col = col
        if year is None or year_start_col is None:
            continue
        month = col - year_start_col + 1
        if not 1 <= month <= 12:
            continue
        v = values_row.iloc[col]
        if pd.isna(v):
            continue
        try:
            usd_m = float(v) / 1000.0
        except (TypeError, ValueError):
            continue
        rows.append({"period": f"{year}-{month:02d}", "rem_usd_m": usd_m})

    if not rows:
        raise RuntimeError("BCH Balanza Cambiaria sheet returned no Remesas rows")
    df = pd.DataFrame(rows).drop_duplicates("period").sort_values("period")
    return _write(out, df, "HND")


def fetch_slv_bcr(data_dir: Path, overwrite: bool = False) -> Path:
    """BCR El Salvador — Livewire SPA scrape (CSRF + filtrar POST), USD M, 1991-."""
    out = data_dir / "slv_bcr_remittances.csv"
    if out.exists() and not overwrite:
        return out
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    rngs = s.get(SLV_RANGES, timeout=30).json()
    last_y = max(int(x["year"]) for x in rngs)
    nmax = len(next(x for x in rngs if int(x["year"]) == last_y)["periodos"]["simbolo"])
    src = s.get(SLV_PAGE, timeout=30).text
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', src).group(1)
    comps = re.findall(r'wire:initial-data="([^"]+)"', src)
    target = next(
        json.loads(_html.unescape(x))
        for x in comps
        if json.loads(_html.unescape(x))["fingerprint"]["name"] == "vista-serie"
    )
    payload = {
        "fingerprint": target["fingerprint"],
        "serverMemo": target["serverMemo"],
        "updates": [
            {"type": "syncInput", "payload": {"name": "yInicio", "value": "1991"}},
            {"type": "syncInput", "payload": {"name": "nInicio", "value": "1"}},
            {"type": "syncInput", "payload": {"name": "yFin", "value": str(last_y)}},
            {"type": "syncInput", "payload": {"name": "nFin", "value": str(nmax)}},
            {"type": "callMethod", "payload": {"id": "a", "method": "filtrar", "params": []}},
        ],
    }
    r = s.post(
        SLV_LW,
        json=payload,
        timeout=60,
        headers={
            "X-CSRF-TOKEN": csrf,
            "X-Livewire": "true",
            "Content-Type": "application/json",
            "Accept": "text/html",
            "Referer": SLV_PAGE,
        },
    )
    r.raise_for_status()
    body_raw = r.json()["effects"]["html"]
    if body_raw is None:
        raise RuntimeError(
            "BCR `filtrar` returned no HTML — requested range exceeds bank's published horizon"
        )
    body = _html.unescape(body_raw)
    pairs = re.findall(
        r'"valorC":\s*([0-9.]+)\s*,\s*"periodo":"\d+"\s*,'
        r'\s*"id_variable":' + str(SLV_VAR) + r'\s*,\s*"fecha":"(\d{4}-\d{2})"',
        body,
    )
    if not pairs:
        raise RuntimeError("BCR response did not contain the expected nValores payload")
    df = (
        pd.DataFrame({"period": [p[1] for p in pairs], "rem_usd_m": [float(p[0]) for p in pairs]})
        .drop_duplicates("period")
        .sort_values("period")
        .reset_index(drop=True)
    )
    return _write(out, df, "SLV")


def fetch_nic_bcn(data_dir: Path, overwrite: bool = False) -> Path:
    """Banco Central de Nicaragua — wide XLS (Año / Ene-Dic / Total), USD M, 2000-."""
    out = data_dir / "nic_bcn_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(NIC_URL)
    resp.raise_for_status()
    raw = pd.read_excel(io.BytesIO(resp.content), sheet_name=0, header=None, engine="xlrd")
    body = raw.iloc[6:].copy()
    body.columns = list(range(raw.shape[1]))
    body = body[pd.to_numeric(body[0], errors="coerce").notna()].copy()
    rows = []
    for _, r0 in body.iterrows():
        year = int(r0[0])
        for m in range(1, 13):
            v = pd.to_numeric(r0[m], errors="coerce")
            if pd.notna(v):
                rows.append({"period": f"{year}-{m:02d}", "rem_usd_m": float(v)})
    df = pd.DataFrame(rows).sort_values("period")
    return _write(out, df, "NIC")


def fetch_jam_boj(data_dir: Path, overwrite: bool = False) -> Path:
    """Bank of Jamaica — ES.RMT.00C "Overall Remittances" inflows, USD M, 2008-."""
    out = data_dir / "jam_boj_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(JAM_URL)
    resp.raise_for_status()
    raw = pd.read_excel(
        io.BytesIO(resp.content), sheet_name="ES.RMT.00C", header=None, engine="xlrd"
    )
    body = raw.iloc[14:].copy()
    body = body[pd.to_datetime(body[0], errors="coerce").notna()]
    df = pd.DataFrame(
        {
            "period": pd.to_datetime(body[0]).dt.strftime("%Y-%m"),
            "rem_usd_m": pd.to_numeric(body[3], errors="coerce"),
        }
    ).dropna().sort_values("period")
    return _write(out, df, "JAM")


def fetch_dom_bcrd(data_dir: Path, overwrite: bool = False) -> Path:
    """Banco Central RD — wide XLSX, file labels millones but values are raw USD."""
    out = data_dir / "dom_bcrd_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(DOM_URL)
    resp.raise_for_status()
    raw = pd.read_excel(io.BytesIO(resp.content), sheet_name="Total", header=None)
    hdr_row = raw.iloc[7]
    years: dict[int, int] = {}
    for j in range(1, raw.shape[1]):
        cell = hdr_row[j]
        if pd.isna(cell):
            continue
        m = pd.Series([str(cell)]).str.extract(r"(\d{4})")[0].iloc[0]
        if m:
            years[j] = int(m)
    rows = []
    for i in range(8, 20):
        mes = str(raw.iloc[i, 0]).strip()
        if mes not in DOM_MES:
            continue
        for j, y in years.items():
            v = pd.to_numeric(raw.iloc[i, j], errors="coerce")
            if pd.notna(v):
                rows.append({"period": f"{y}-{DOM_MES[mes]:02d}", "rem_usd_m": float(v) / 1e6})
    df = pd.DataFrame(rows).sort_values("period")
    return _write(out, df, "DOM")


def fetch_mex_banxico(data_dir: Path, overwrite: bool = False) -> Path:
    """BANXICO SieInternet CE81/SE27803 — session-based CSV export, USD M, 1995-."""
    out = data_dir / "mex_banxico_remittances.csv"
    if out.exists() and not overwrite:
        return out
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    s.get(
        MEX_PAGE,
        params={"accion": "consultarCuadro", "idCuadro": "CE81", "locale": "es"},
        timeout=30,
    )
    r = s.post(
        MEX_PAGE,
        params={"accion": "consultarSeries"},
        timeout=60,
        data={
            "series": "SE27803",
            "anoInicial": "1995",
            "anoFinal": END[:4],
            "idCuadro": "CE81",
            "sector": "1",
            "version": "3",
            "locale": "es",
            "metadatosWeb": "true",
            "formatoHorizontal": "false",
            "formatoCSV.x": "1",
            "formatoCSV.y": "1",
        },
    )
    r.raise_for_status()
    text = r.content.decode("latin-1")
    rows = []
    for ln in text.splitlines():
        m = re.match(r"^(\d{2})/(\d{2})/(\d{4}),\s*([0-9.]+)\s*$", ln)
        if m:
            d, mo, y, v = m.groups()
            rows.append({"period": f"{y}-{mo}", "rem_usd_m": float(v)})
    if not rows:
        raise RuntimeError("BANXICO export returned no data rows")
    df = pd.DataFrame(rows).sort_values("period")
    return _write(out, df, "MEX")


def fetch_col_banrep(data_dir: Path, overwrite: bool = False) -> Path:
    """BanRep DSBB legacy XLS snapshot (currently ends 2020-12)."""
    out = data_dir / "col_banrep_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(COL_URL)
    resp.raise_for_status()
    raw = pd.read_excel(
        io.BytesIO(resp.content), sheet_name="remesas mensuales", header=None, engine="xlrd"
    )
    rows = []
    for _, row in raw.iterrows():
        cell = str(row[0]).strip()
        m = re.match(r"^(\d{4})\s+([A-Z]{3})", cell)
        if not m:
            continue
        y, mes = m.group(1), m.group(2)
        v = pd.to_numeric(row[1], errors="coerce")
        if pd.notna(v) and mes in COL_MES:
            rows.append({"period": f"{y}-{COL_MES[mes]:02d}", "rem_usd_m": float(v)})
    if not rows:
        raise RuntimeError("BanRep DSBB XLS returned no parseable rows")
    df = (
        pd.DataFrame(rows).drop_duplicates("period").sort_values("period")
    )
    return _write(out, df, "COL")


def fetch_bra_bcb(data_dir: Path, overwrite: bool = False) -> Path:
    """BCB SGS 22730 — Transferências pessoais — Recebimentos, USD M, 1995-."""
    out = data_dir / "bra_bcb_remittances.csv"
    if out.exists() and not overwrite:
        return out
    resp = http_get(BRA_URL)
    resp.raise_for_status()
    j = resp.json()
    df = pd.DataFrame(j)
    df["period"] = pd.to_datetime(df["data"], format="%d/%m/%Y").dt.strftime("%Y-%m")
    df["rem_usd_m"] = df["valor"].astype(float)
    return _write(out, df[["period", "rem_usd_m"]].sort_values("period"), "BRA")


def fetch_pry_bcp(data_dir: Path, overwrite: bool = False) -> Path:
    """BCP Paraguay — Cloudflare-protected XLSX via curl_cffi (chrome120)."""
    out = data_dir / "pry_bcp_remittances.csv"
    if out.exists() and not overwrite:
        return out
    from curl_cffi import requests as cr
    import openpyxl

    r = cr.get(PRY_URL, impersonate="chrome120", timeout=90)
    r.raise_for_status()
    wb = openpyxl.load_workbook(io.BytesIO(r.content), data_only=True)
    ws = wb["Hoja1"]
    rows: list[dict] = []
    year: int | None = None
    for row in ws.iter_rows(values_only=True):
        if not row or row[0] is None:
            continue
        head = str(row[0]).strip().split()[0]
        if head.isdigit() and 1990 < int(head) < 2100:
            year = int(head)
        elif head in PRY_MES and year is not None and row[15] is not None:
            try:
                total = float(row[15])
            except Exception:
                continue
            rows.append({"period": f"{year}-{PRY_MES[head]:02d}", "rem_usd_m": total / 1000.0})
    if not rows:
        raise RuntimeError("BCP XLSX returned no parseable rows")
    df = pd.DataFrame(rows).drop_duplicates("period").sort_values("period")
    return _write(out, df, "PRY")


COUNTRY_FETCHERS = {
    "GTM": fetch_gtm_banguat,
    "HND": fetch_hnd_bch,
    "SLV": fetch_slv_bcr,
    "NIC": fetch_nic_bcn,
    "JAM": fetch_jam_boj,
    "DOM": fetch_dom_bcrd,
    "MEX": fetch_mex_banxico,
    "COL": fetch_col_banrep,
    "BRA": fetch_bra_bcb,
    "PRY": fetch_pry_bcp,
}
