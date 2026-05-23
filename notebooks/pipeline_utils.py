from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import auc, average_precision_score, precision_recall_curve, roc_curve

PANEL = ["GTM", "HND", "SLV", "MEX", "NIC", "DOM", "JAM", "COL", "BRA", "PRY"]
START = "2005-01"
END = "2026-04"
TAU = -0.05
HORIZON = 3

CBP_ISO = {
    "GUATEMALA": "GTM",
    "HONDURAS": "HND",
    "EL SALVADOR": "SLV",
    "MEXICO": "MEX",
    "NICARAGUA": "NIC",
    "DOMINICAN REPUBLIC": "DOM",
    "JAMAICA": "JAM",
    "COLOMBIA": "COL",
    "PARAGUAY": "PRY",
    "BRAZIL": "BRA",
}

MONTH_MAP = {
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
}


def _zscore_by_country(series: pd.Series, min_periods: int = 24) -> pd.Series:
    out = []
    for _, grp in series.groupby(level="isocode"):
        mu = grp.expanding(min_periods).mean()
        sd = grp.expanding(min_periods).std().replace(0, np.nan)
        out.append(((grp - mu) / sd).fillna(0.0))
    return pd.concat(out).sort_index()


def _build_cbp(data_dir: Path) -> pd.DataFrame:
    cbp = pd.read_csv(data_dir / "cbp_encounters.csv")
    cbp["Citizenship"] = cbp["Citizenship"].astype(str).str.upper().str.strip()
    cbp = cbp[cbp["Citizenship"].isin(CBP_ISO)].copy()
    cbp["isocode"] = cbp["Citizenship"].map(CBP_ISO)
    cbp["month"] = cbp["Month (abbv)"].astype(str).str.upper().map(MONTH_MAP)
    fy = pd.to_numeric(cbp["Fiscal Year"].astype(str).str.extract(r"(\d{4})")[0], errors="coerce")
    cbp = cbp[fy.notna()].copy()
    fy = fy.loc[cbp.index].astype(int)
    cbp["year"] = np.where(cbp["month"].between(10, 12), fy - 1, fy)
    cbp["period"] = cbp["year"].astype(str) + "-" + cbp["month"].astype(int).astype(str).str.zfill(2)
    out = cbp.groupby(["isocode", "period"], as_index=False)["Encounter Count"].sum()
    out = out.rename(columns={"Encounter Count": "cbp_encounters"})
    out["period"] = pd.PeriodIndex(out["period"], freq="M")
    return out


def build_panel(data_dir: str = "Data", start: str = START, end: str = END, tau: float = TAU) -> pd.DataFrame:
    data_path = Path(data_dir)
    periods = pd.period_range(start, end, freq="M")

    remit_files = [
        "gtm_banguat_remittances.csv",
        "hnd_bch_remittances.csv",
        "slv_bcr_remittances.csv",
        "mex_banxico_remittances.csv",
        "nic_bcn_remittances.csv",
        "dom_bcrd_remittances.csv",
        "jam_boj_remittances.csv",
        "col_banrep_remittances.csv",
        "bra_bcb_remittances.csv",
        "pry_bcp_remittances.csv",
    ]
    rem_list = [pd.read_csv(data_path / f, usecols=["isocode", "period", "rem_usd_m"]) for f in remit_files]
    rem = pd.concat(rem_list, ignore_index=True)
    rem["period"] = pd.PeriodIndex(rem["period"], freq="M")
    rem = rem[(rem["period"] >= periods.min()) & (rem["period"] <= periods.max())]

    full = pd.MultiIndex.from_product([PANEL, periods], names=["isocode", "period"]).to_frame(index=False)
    panel = full.merge(rem, on=["isocode", "period"], how="left")

    cpi = pd.read_csv(data_path / "us_cpi_fred.csv")
    cpi["period"] = pd.PeriodIndex(pd.to_datetime(cpi["observation_date"]), freq="M")
    cpi = cpi.rename(columns={"CPIAUCSL": "cpi"})[["period", "cpi"]]
    panel = panel.merge(cpi, on="period", how="left")
    panel["cpi"] = panel["cpi"].interpolate().ffill().bfill()

    panel["rem_real"] = panel["rem_usd_m"] / panel["cpi"] * 100.0
    panel = panel.sort_values(["isocode", "period"])
    # Target driver uses nominal USD growth, not CPI-deflated.
    # The bank holds nominal USD reserves; the precautionary line and emergency
    # premium are quoted in nominal basis points; the FX-intervention cost is
    # nominal. CPI deflation was the inherited macro-literature default but is
    # not what the FX-reserves decision actually requires. `rem_real` is kept
    # in the panel for diagnostic plots only.
    panel["g"] = panel.groupby("isocode")["rem_usd_m"].transform(lambda s: s / s.shift(12) - 1.0)
    panel["stress"] = (panel["g"] <= tau).astype("Int8")

    conflict = pd.read_csv(data_path / "ucdp_events.csv")
    conflict["period"] = pd.PeriodIndex(conflict["period"], freq="M")
    conflict["conflict"] = np.log1p(conflict["events"].fillna(0))
    conflict["conflict_deaths"] = np.log1p(conflict["deaths"].fillna(0))
    panel = panel.merge(
        conflict[["isocode", "period", "events", "deaths", "conflict", "conflict_deaths"]],
        on=["isocode", "period"],
        how="left",
    )
    for col in ["events", "deaths", "conflict", "conflict_deaths"]:
        panel[col] = panel[col].fillna(0)

    cbp = _build_cbp(data_path)
    panel = panel.merge(cbp, on=["isocode", "period"], how="left")

    trends = pd.read_csv(data_path / "google_trends_migration.csv")
    trends["period"] = pd.PeriodIndex(trends["period"], freq="M")

    origin = trends[trends["isocode"] != "US"].copy()
    general = (
        origin[origin["bucket"] == "general"]
        .groupby(["isocode", "period"], as_index=False)["value"]
        .mean()
        .rename(columns={"value": "imm_general"})
    )
    location = (
        origin[origin["bucket"] == "location"]
        .groupby(["isocode", "period"], as_index=False)["value"]
        .mean()
        .rename(columns={"value": "imm_location"})
    )
    panel = panel.merge(general, on=["isocode", "period"], how="left")
    panel = panel.merge(location, on=["isocode", "period"], how="left")

    us = trends[trends["isocode"] == "US"].copy()
    if not us.empty:
        us_g = (
            us[us["bucket"] == "general"]
            .groupby("period", as_index=False)["value"]
            .mean()
            .rename(columns={"value": "us_imm_general"})
        )
        us_l = (
            us[us["bucket"] == "location"]
            .groupby("period", as_index=False)["value"]
            .mean()
            .rename(columns={"value": "us_imm_location"})
        )
        panel = panel.merge(us_g, on="period", how="left")
        panel = panel.merge(us_l, on="period", how="left")
    else:
        panel["us_imm_general"] = np.nan
        panel["us_imm_location"] = np.nan

    panel = panel.set_index(["isocode", "period"]).sort_index()
    panel["imm_general_z"] = _zscore_by_country(panel["imm_general"])
    panel["imm_location_z"] = _zscore_by_country(panel["imm_location"])
    panel["imm_cbp_z"] = _zscore_by_country(np.log1p(panel["cbp_encounters"]))
    panel["conflict_z"] = _zscore_by_country(panel["conflict"])
    panel["imm_index"] = panel[["imm_general_z", "imm_location_z", "imm_cbp_z"]].mean(axis=1)

    us_general = panel["us_imm_general"].groupby(level="period").first()
    us_location = panel["us_imm_location"].groupby(level="period").first()
    us_general_z = ((us_general - us_general.expanding(24).mean()) / us_general.expanding(24).std()).fillna(0)
    us_location_z = ((us_location - us_location.expanding(24).mean()) / us_location.expanding(24).std()).fillna(0)
    panel["us_imm_general_z"] = panel.index.get_level_values("period").map(us_general_z)
    panel["us_imm_location_z"] = panel.index.get_level_values("period").map(us_location_z)

    panel = panel.reset_index()
    return panel


def build_target(panel: pd.DataFrame, horizon: int = HORIZON) -> pd.Series:
    idx = panel.set_index(["isocode", "period"]).index
    stress = panel.set_index(["isocode", "period"])["stress"].astype(float)
    inc = pd.concat([stress.groupby(level="isocode").shift(-k) for k in range(1, horizon + 1)], axis=1).max(axis=1)
    return pd.Series(inc.values, index=idx, name="inc")


def _history_block(stress: pd.Series) -> pd.DataFrame:
    hist = pd.DataFrame(index=stress.index)
    for w in [1, 3, 6, 12, 24]:
        hist[f"stress_rm{w}"] = stress.groupby(level="isocode").transform(
            lambda s: s.shift(1).rolling(w, min_periods=1).mean()
        )

    def since(x: pd.Series) -> pd.Series:
        out = []
        last = -1
        for v in x.values:
            if pd.isna(v):
                out.append(np.nan)
            elif v == 1:
                last = 0
                out.append(0)
            elif last < 0:
                out.append(1)
            else:
                last += 1
                out.append(last)
        return pd.Series(out, index=x.index)

    def ongoing(x: pd.Series) -> pd.Series:
        out = []
        run = 0
        for v in x.values:
            if pd.isna(v):
                out.append(0)
                run = 0
            elif v == 1:
                run += 1
                out.append(run)
            else:
                run = 0
                out.append(0)
        return pd.Series(out, index=x.index)

    hist["stress_since"] = stress.groupby(level="isocode").transform(lambda s: since(s.shift(1)))
    hist["stress_ongoing"] = stress.groupby(level="isocode").transform(lambda s: ongoing(s.shift(1)))
    return hist.fillna(0)


def build_model_inputs(panel: pd.DataFrame, horizon: int = HORIZON) -> Tuple[pd.DataFrame, pd.Series, Dict[str, list[str]]]:
    df = panel.copy()
    df["period"] = pd.PeriodIndex(df["period"], freq="M")
    df = df.set_index(["isocode", "period"]).sort_index()

    y = build_target(df.reset_index(), horizon=horizon)

    stress = df["stress"].astype(float)
    x_hist = _history_block(stress)

    def lag(s: pd.Series, k: int = 2) -> pd.Series:
        return s.groupby(level="isocode").shift(k)

    x_imm = pd.DataFrame(
        {
            "imm_general_z_l2": lag(df["imm_general_z"], 2),
            "imm_location_z_l2": lag(df["imm_location_z"], 2),
            "imm_cbp_z_l2": lag(df["imm_cbp_z"], 2),
            "imm_index_l2": lag(df["imm_index"], 2),
            "us_imm_general_z_l1": lag(df["us_imm_general_z"], 1),
            "us_imm_location_z_l1": lag(df["us_imm_location_z"], 1),
            "imm_cbp_l2_log": np.log1p(lag(df["cbp_encounters"], 2).clip(lower=0)),
        },
        index=df.index,
    )
    x_con = pd.DataFrame(
        {
            "conflict_l2": lag(df["conflict"], 2),
            "conflict_z_l2": lag(df["conflict_z"], 2),
        },
        index=df.index,
    )
    iso_dummies = pd.get_dummies(df.index.get_level_values("isocode"), prefix="iso", drop_first=True)
    iso_dummies.index = df.index

    x = pd.concat([x_hist, x_imm, x_con, iso_dummies], axis=1).fillna(0)
    ablations = {
        "H (history only)": [c for c in x.columns if c.startswith("stress_") or c.startswith("iso_")],
        "H + Conflict": [c for c in x.columns if c.startswith("stress_") or c.startswith("iso_") or c.startswith("conflict_")],
        "H + Conflict + Immigration": list(x.columns),
    }
    return x, y, ablations


def rolling_predictions(
    x: pd.DataFrame,
    y: pd.Series,
    n_splits: int = 24,
    gap: int = 2,
    random_state: int = 42,
) -> pd.Series:
    periods = np.array(sorted(x.index.get_level_values("period").unique()))
    pidx = x.index.get_level_values("period")
    preds = pd.Series(np.nan, index=x.index, dtype=float)

    for k in range(n_splits):
        test_period = periods[-(n_splits - k)]
        cutoff = periods[-(n_splits - k) - gap - 1]
        train_mask = (pidx <= cutoff) & y.notna()
        test_mask = (pidx == test_period) & y.notna()
        if train_mask.sum() < 50 or test_mask.sum() == 0:
            continue
        model = RandomForestClassifier(
            max_depth=4,
            max_features=0.2,
            min_samples_leaf=100,
            n_jobs=-1,
            random_state=random_state,
        )
        model.fit(x.loc[train_mask], y.loc[train_mask].astype(int))
        preds.loc[test_mask] = model.predict_proba(x.loc[test_mask])[:, 1]

    return preds


def evaluate_probabilities(y_true: pd.Series, prob: pd.Series) -> Dict[str, float]:
    idx = y_true.dropna().index.intersection(prob.dropna().index)
    y = y_true.loc[idx].astype(int).values
    p = prob.loc[idx].values
    fpr, tpr, _ = roc_curve(y, p)
    pr, rc, _ = precision_recall_curve(y, p)
    return {
        "auc": float(auc(fpr, tpr)),
        "ap": float(average_precision_score(y, p)),
        "base_rate": float(y.mean()),
        "n": int(len(y)),
        "fpr": fpr,
        "tpr": tpr,
        "precision": pr,
        "recall": rc,
        "y": y,
        "p": p,
    }


def decision_cost_table(y: np.ndarray, p: np.ndarray, v_p: float = 1.0, v_d: float = 7.0) -> Tuple[pd.DataFrame, float]:
    grid = np.linspace(0.001, 0.999, 199)
    costs = []
    for c in grid:
        yb = (p > c).astype(int)
        fn = int(((yb == 0) & (y == 1)).sum())
        fp = int(((yb == 1) & (y == 0)).sum())
        tp = int(((yb == 1) & (y == 1)).sum())
        costs.append((v_d * fn + v_p * fp + v_p * tp) / len(y))
    costs = np.array(costs)
    c_star = float(grid[np.argmin(costs)])

    def metrics(cutoff: float, name: str) -> dict:
        yb = (p > cutoff).astype(int)
        fn = int(((yb == 0) & (y == 1)).sum())
        fp = int(((yb == 1) & (y == 0)).sum())
        tp = int(((yb == 1) & (y == 1)).sum())
        return {
            "rule": name,
            "cutoff": round(cutoff, 3),
            "trigger_rate": round((tp + fp) / len(y), 3),
            "precision": round(tp / max(tp + fp, 1), 3),
            "recall": round(tp / max(tp + fn, 1), 3),
            "fn": fn,
            "fp": fp,
            "expected_cost": round((v_d * fn + v_p * fp + v_p * tp) / len(y), 3),
        }

    fpr, tpr, thr = roc_curve(y, p)
    youden = float(thr[np.argmax(tpr - fpr)])

    table = pd.DataFrame(
        [
            metrics(c_star, "optimal c*"),
            metrics(0.5, "default c=0.5"),
            metrics(youden, "Youden J"),
        ]
    )
    return table, c_star
