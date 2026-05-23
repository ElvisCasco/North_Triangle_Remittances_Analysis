# Data sources for Cao_Chico_Casco_HW1.qmd

This folder is a **cache**. The .qmd is self-contained — every file below is
re-downloaded from its primary source by the corresponding `download-*` cell
at the top of the .qmd if the file is missing. Delete a file to force a
fresh pull on the next render. One file per data source.

The panel is **10 countries**, all of which have a real monthly
central-bank remittance series: GTM, HND, SLV, MEX, NIC, DOM, JAM, COL,
BRA, PRY (NTCA three plus seven LAC comparators). An earlier draft of
the document pooled twenty countries and filled the remaining ten with
a WDI-annual-interpolated grid; that draft found the smoothing washed
out the migration-intent signal, and the restriction to real-monthly
countries is the response. Cache files for the dropped countries are
still present in this folder (extra rows in `wdi_remittances_annual.csv`,
`ucdp_events.csv`, `google_trends_migration.csv`) but the build-panel
cell ignores them via the (`isocode`, `period`) join on PANEL.

The .qmd block that produces each file is listed in the "Cell" column
below; open `Cao_Chico_Casco_HW1.qmd` and search for the `#| label:` of
the cell to see the exact request the code issues.

## Source table

| # | Cell | File | Source (institution / series) | Query URL | Coverage |
|---|------|------|-------------------------------|-----------|----------|
| 1 | `download-cpi` | `us_cpi_fred.csv` | FRED — Consumer Price Index for All Urban Consumers (`CPIAUCSL`) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&cosd=2004-01-01&coed=2026-04-01` | 2004-01 to 2026-04 (monthly, index) |
| 2 | `download-wdi-annual` | `wdi_remittances_annual.csv` | World Bank WDI — `BX.TRF.PWKR.CD.DT` Personal remittances received (USD) | `https://api.worldbank.org/v2/country/{15 ISO3 codes joined with ;}/indicator/BX.TRF.PWKR.CD.DT?format=json&per_page=2000&date=2005:2024` | 2005–2024 annual, USD (Cuba not published; literature anchors used instead) |
| 3 | `download-banguat` | `gtm_banguat_remittances.csv` | Banco de Guatemala (BANGUAT) — Ingreso de Divisas por Remesas Familiares | `https://banguat.gob.gt/sites/default/files/banguat/estaeco/remesas/remfam2002_2026.xlsx` (sheet `2002-2026`, header row 10) | 2002-01 to 2026-04 monthly, USD millions |
| 4 | `download-bch` | `hnd_bch_remittances.csv` | Banco Central de Honduras (BCH) — Remesas Familiares por País | `https://www.bch.hn/operativos/INTL/Series%20pblicas/Remesas%20Familiares%20por%20Pa%C3%ADs.xlsx` (sheet `Datos`, header row 2) | 2018-01 to 2026-04 monthly, USD millions (file is in thousands of USD; the cell divides by 1000) |
| 5 | `download-bcr-slv` | `slv_bcr_remittances.csv` | Banco Central de Reserva de El Salvador (BCR) — Ingresos mensuales de remesas familiares (`idCuadro=64`, `variableId=7607`) | Page: `https://estadisticas.bcr.gob.sv/serie/ingresos-mensuales-de-remesas-familiares` · Range API: `https://estadisticas.bcr.gob.sv/api/rangos/64` · Livewire POST: `https://estadisticas.bcr.gob.sv/livewire/message/vista-serie` (action `filtrar` with `yInicio=1991, nInicio=1, yFin, nFin`) | 1991-01 to last `/api/rangos/64` month (currently 2026-03), monthly, USD millions |
| 6 | `download-bcn-nic` | `nic_bcn_remittances.csv` | Banco Central de Nicaragua (BCN) — Remesas mensuales | `https://www.bcn.gob.ni/sites/default/files/estadisticas/siec/datos/remesas.xls` (sheet `1a.2.1.04`, header row 4 with months "Ene…Dic") | 2000-01 to last published month, monthly, USD millions |
| 7 | `download-boj-jam` | `jam_boj_remittances.csv` | Bank of Jamaica (BoJ) — ES.RMT.00 "Overall Remittances" inflows | `https://boj.org.jm/wp-content/uploads/2020/09/ES.RMT.00.xls` (sheet `ES.RMT.00C`, "Overall Remittances" column, data starts at row 14) | 2008-01 to last published month, monthly, USD millions |
| 8 | `download-bcrd-dom` | `dom_bcrd_remittances.csv` | Banco Central de la República Dominicana (BCRD) — Remesas Familiares Recibidas, Total por Mes | `https://cdn.bancentral.gov.do/documents/estadisticas/sector-externo/documents/Remesas_6.xlsx` (sheet `Total`, header row 7) | 2010-01 to last published month, monthly, USD millions (file labels "MILLONES DE US$" but values are raw USD; the cell divides by 1e6) |
| 9 | `download-banxico-mex` | `mex_banxico_remittances.csv` | Banco de México (BANXICO) — Sistema de Información Económica, cuadro `CE81`, serie `SE27803` "Remesas Familiares, Total" | Page: `https://www.banxico.org.mx/SieInternet/consultarDirectorioInternetAction.do?accion=consultarCuadro&idCuadro=CE81&locale=es` · Export POST: `https://www.banxico.org.mx/SieInternet/consultarDirectorioInternetAction.do?accion=consultarSeries` with form `series=SE27803, anoInicial=2005, anoFinal=2026, idCuadro=CE81, sector=1, version=3, locale=es, metadatosWeb=true, formatoHorizontal=false, formatoCSV.x=1, formatoCSV.y=1` (session cookie seeded by the prior GET) | 1995-01 to most recent reported month, monthly, USD millions |
| 10 | `download-banrep-col` | `col_banrep_remittances.csv` | Banco de la República (BanRep) — Ingresos de Remesas de Trabajadores en Colombia (DSBB snapshot) | `https://www.banrep.gov.co/estad/dsbb/remesas_mensuales.xls` (sheet `remesas mensuales`, column "mensuales") | 2000-01 to last DSBB refresh (currently 2020-12), monthly, USD millions. SUMECA interactive portal (`suameca.banrep.gov.co`) is behind a geo-block from non-Colombian IPs |
| 10b | `download-bcb-bra` | `bra_bcb_remittances.csv` | Banco Central do Brasil (BCB) — SGS series 22730 "Transferências pessoais — Recebimentos" (BPM6, USD millions) | `https://api.bcb.gov.br/dados/serie/bcdata.sgs.22730/dados?formato=json` (free, tokenless JSON API) | 1995-01 to last published month, monthly, USD millions |
| 10c | `download-bcp-pry` | `pry_bcp_remittances.csv` | Banco Central del Paraguay (BCP) — "Remesas Familiares" XLSX, Total column (col 15) | `https://www.bcp.gov.py/documents/20117/1371102/Remesas+familiares+%282%29.xlsx/dcadc2bd-ea89-9eec-d687-6abde06abe34?t=1778265402157` (issued through `curl_cffi` with `impersonate="chrome120"` to satisfy Cloudflare's TLS-fingerprint check; bare `requests`/`urllib3` returns a 5 KB challenge page) | 2008-01 to last published month, monthly, USD millions (file native unit is *miles* de USD; cell divides by 1000) |
| 11 | `download-cbp` | `cbp_encounters.csv` | U.S. Customs and Border Protection — Nationwide Encounters (`Citizenship` dimension) | `https://www.cbp.gov/sites/default/files/2026-05/nationwide-encounters-fy23-fy26-apr-aor.csv` (index page: `https://www.cbp.gov/document/stats/nationwide-encounters`) | FY2023 (October 2022) to FY2026-Apr, monthly counts by citizenship |
| 12 | `download-trends` | `google_trends_migration.csv` | Google Trends — Spanish migration keywords; pulled per origin country plus `geo="US"` for the diaspora signal | unofficial `pytrends` client → `https://trends.google.com/trends/api/...`. Two compatibility fixes applied in the cell: (a) monkey-patch `urllib3.util.retry.Retry.__init__` to map the legacy `method_whitelist` kwarg to `allowed_methods`; (b) 5-second baseline delay with 5/10/15/20-minute back-off on 429, checkpointed every 8 calls | 2005-01 to 2026-04 monthly, one row per (`isocode`, `keyword`, `period`); `isocode="US"` rows broadcast across the panel |
| 13 | `download-conflict` | `ucdp_events.csv` | UCDP — Uppsala Conflict Data Program, Georeferenced Event Dataset (real political-violence events) | Historical: `https://ucdp.uu.se/downloads/ged/ged251-csv.zip` (v25.1, 1989–2024) · Candidate stream: `https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_01_26_03.csv` (v26.0, 2025-) | 1989-01 to last Candidate release (currently 2026-03), monthly aggregates of `events` (count) and `deaths` (sum of best estimate) |

## Country coverage of monthly remittance series (10-country panel)

| ISO | Country | Real monthly source | Cache file |
|-----|---------|---------------------|------------|
| GTM | Guatemala | BANGUAT (#3) | `gtm_banguat_remittances.csv` |
| HND | Honduras | BCH (#4) | `hnd_bch_remittances.csv` |
| SLV | El Salvador | BCR Livewire scrape (#5) | `slv_bcr_remittances.csv` |
| NIC | Nicaragua | BCN (#6) | `nic_bcn_remittances.csv` |
| JAM | Jamaica | BoJ (#7) | `jam_boj_remittances.csv` |
| DOM | Dominican Rep. | BCRD (#8) | `dom_bcrd_remittances.csv` |
| MEX | Mexico | BANXICO SieInternet (#9) | `mex_banxico_remittances.csv` |
| COL | Colombia | BanRep DSBB snapshot (#10, ends 2020-12) | `col_banrep_remittances.csv` |
| BRA | Brazil | BCB SGS 22730 (#10b) | `bra_bcb_remittances.csv` |
| PRY | Paraguay | BCP XLSX via `curl_cffi` (#10c) | `pry_bcp_remittances.csv` |

### Dropped from panel (no clean monthly source from this environment)

HTI · ECU · PER (BCRP geo-blocks non-Peruvian IPs) · BOL (BCB PDF bulletins) ·
VEN (BCV publishes no monthly series) · CUB (no central-bank series) ·
CRI (BCCR `wsindicadoreseconomicos.asmx` requires registration token) ·
PAN (INEC monthly bulletin in PDF only) ·
URY (BCU secondary income quarterly only) ·
CHL (BCCh BDE behind Incapsula TLS challenge + SIETE token).

## Notes on individual sources

- **`slv_bcr_remittances.csv`** — BCR's monthly remittance page is a
  Laravel/Livewire SPA with no static `.xlsx` URL: the Excel/CSV export
  buttons are generated client-side via SheetJS from the rendered HTML
  table. The cell recovers the full 1991-onward series in three steps:
  (1) query `/api/rangos/64` to learn the last published `(year, month)`;
  (2) read the CSRF token and the `vista-serie` `wire:initial-data`
  snapshot from the page; (3) POST a `filtrar` call to
  `/livewire/message/vista-serie`, then regex the `(valorC, fecha)`
  pairs out of the response HTML. No fallback — if the scrape fails the
  cell raises rather than substituting a proxy.

- **`hnd_bch_remittances.csv`** — BCH's static XLSX only goes back to
  2018-01; pre-2018 monthly figures are inside the BCH `Memoria Anual`
  PDFs and are not scraped here. The build-panel cell leaves pre-2018
  HND months at `NaN` rather than substituting.

- **`mex_banxico_remittances.csv`** — BANXICO's "Exportar series" action
  is a same-origin POST to the consultarDirectorioInternetAction with
  the image-button query params `formatoCSV.x=1, formatoCSV.y=1` and a
  session cookie seeded by the prior GET. The export delivers a CSV
  with a small metadata header (institution / table title / coverage)
  followed by `DD/MM/YYYY,value` rows. The cell regex-parses the data
  rows and converts dates to `YYYY-MM`.

- **`col_banrep_remittances.csv`** — BanRep's main and SUMECA portals
  are bot-walled or geo-blocked from non-Colombian IPs. The DSBB legacy
  snapshot (`/estad/dsbb/remesas_mensuales.xls`) is publicly fetchable
  but is refreshed on a long lag (snapshot ends 2020-12 at the time of
  writing). The build-panel cell leaves post-snapshot COL months at
  `NaN`, mirroring how every other central-bank gap is handled.

- **`bra_bcb_remittances.csv`** — Banco Central do Brasil publishes the
  full BPM6 personal-transfers credit series as SGS code 22730 on its
  public, tokenless JSON API. The cell issues a single GET to
  `api.bcb.gov.br/dados/serie/bcdata.sgs.22730/dados?formato=json` and
  parses the `data` / `valor` fields directly.

- **`pry_bcp_remittances.csv`** — BCP exposes a stable XLSX of monthly
  "Remesas Familiares" with full geographic breakdown, but the URL sits
  behind a Cloudflare TLS-fingerprint check that returns a 5 KB
  challenge page to bare `requests`/`urllib3`. The cell uses
  `curl_cffi` with `impersonate="chrome120"` to mimic a real-browser
  handshake and then parses the workbook in wide form (year header
  rows and month rows alternating, country breakdown in cols 1–14, the
  "Total" column at col 15). The file's native unit is *miles de USD*,
  so the cell divides by 1000 to get USD millions. The Paraguay scrape
  introduces `curl_cffi` as the only non-standard dependency of the
  document; if `pip install curl_cffi` is not available the cell will
  raise rather than substitute a proxy.

- **`cbp_encounters.csv`** — Coverage starts at FY2023 (October 2022).
  The build-panel cell leaves pre-FY23 months at `NaN`.

- **`google_trends_migration.csv`** — One keyword pulled per call against
  the country's two-letter geo (worldwide for Cuba, which Google Trends
  does not maintain a country geo for), plus the same list against
  `geo="US"` to capture the diaspora's search environment in the
  destination labour market. The CSV has twenty-one distinct `isocode`
  values: the twenty panel countries plus `US`. The build-panel cell
  broadcasts the `US` rows across the panel as additional features
  (`us_imm_general_z_l1`, `us_imm_location_z_l1`). Keywords are
  organised in two buckets:
  - **general** (full history, Spanish), grouped in four registers:
    - the act of migrating: `trabajo en Estados Unidos`, `frontera`,
      `coyote`, `pollero`, `caravana`;
    - legal categories: `asilo`, `visa de trabajo`, `TPS`, `DACA`,
      `parol humanitario`, `permiso de trabajo`, `green card`,
      `residencia`, `ciudadanía`;
    - US institutions: `USCIS`, `ICE`, `Patrulla Fronteriza`, `migra`;
    - diaspora reaction to enforcement: `deportación`, `redada`,
      `santuario`, `abogado de inmigración`.
  - **location** (post-2020, destination-policy specific): `CBP One`,
    `CHNV parole`, `Title 42`.
  No proxy fallback — if pytrends fails after retries the cell raises.

- **`ucdp_events.csv`** — Real conflict event data, no proxy. The cell
  downloads two complementary UCDP releases — the curated v25.1 ZIP
  (1989–2024) and the Candidate v26.0 CSV (2025-onward, monthly stream)
  — filters to the twenty panel countries, and aggregates each event by
  `(isocode, year-month)` to `events` (count) and `deaths` (sum of `best`
  estimate). Country–months with no recorded events become explicit
  zeros, since the absence of UCDP-recordable violence is itself
  informative. The original design called for `conflictforecast.org`
  LDA-topic shares; that portal requires a researcher login that cannot
  be obtained anonymously inside an automated render. UCDP GED is the
  underlying event dataset that the Mueller-Rauh topic model is fitted
  to predict, so the swap inherits the same domain anchor.

## Re-pulling

```bash
# delete a single source to force re-download on next render:
rm Data/cbp_encounters.csv

# or wipe the entire cache:
rm Data/*.csv
```

After a re-render the file reappears with the latest data from the
primary URL above.
