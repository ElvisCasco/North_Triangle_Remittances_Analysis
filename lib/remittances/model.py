"""Modeling utilities for the 5-country incidence forecast.

Headline spec:

- Target driver: monthly YoY growth rate `g` from `build_panel` (no 3-month
  rolling smoothing). Stress = `g <= -0.05`. Target = incidence within h=3 months
  (any stress month in [t+1, t+h]). Incidence chosen over onset because the
  FX-reserves decision needs reserves for any shortfall in the horizon, not
  just new episodes — see METHODOLOGY §3.
- Panel: 5 countries (SLV, HND, JAM, GTM, NIC), 2006-01 onward
- Pooled with `iso_*` one-hot dummies
- Naive baseline (persistence) + Random Forest, fixed hyperparameters
- 3 nested ablations: history / +labor+policy / +migration (full)
- Rolling pseudo-OOS CV via `panelsplit.PanelSplit`, 24 quarterly folds
  (`test_size=3`), expanding train window, gap = h-1 = 2

All blocks deliberately exclude conflict, CBP encounters, FX, and the composite
imm_index (see METHODOLOGY §5 for rationale).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    auc,
    average_precision_score,
    precision_recall_curve,
    roc_curve,
)

from remittances.features import incidence_target

SELECTED = ["SLV", "HND", "GTM", "NIC"]
HORIZON = 3
MODELING_START = "2006-01"

# Jamaica is dependence-qualified (16% rem/GDP) and has a clean monthly series,
# but is excluded from the modeling panel because its remittance flow is only
# ~68% US-sourced (vs ~90-97% for the other four countries; UK 13.5%, Canada
# 9% account for most of the rest). Our feature set is built around US-side
# signals (Hispanic UE, US construction/leisure UE, US policy regimes, Google
# Trends geo=US), so the channel match with Jamaica's actual transmission is
# weak. See paper introduction and METHODOLOGY §3 for the full rationale.


def load_modeling_panel(
    data_dir: Path,
    selected: list[str] | None = None,
    start: str = MODELING_START,
    horizon: int = HORIZON,
) -> pd.DataFrame:
    """Load panel + labor + policy, restrict to selected countries, compute target.

    Uses the monthly YoY `g` and `stress` columns already computed in
    `build_panel` (pipeline_utils.py). No 3-month rolling smoothing.
    """
    selected = selected or SELECTED
    data_dir = Path(data_dir)

    panel = pd.read_csv(data_dir / "panel_monthly.csv")
    panel["period"] = pd.PeriodIndex(panel["period"], freq="M")
    panel = panel.sort_values(["isocode", "period"]).reset_index(drop=True)
    # `stress` arrives as nullable Int8; cast to float so onset_target can
    # treat it as 0/1 with NaN warmup.
    panel["stress"] = pd.to_numeric(panel["stress"], errors="coerce")

    labor = pd.read_csv(data_dir / "us_labor_market.csv")
    labor["period"] = pd.PeriodIndex(labor["period"], freq="M")
    policy = pd.read_csv(data_dir / "us_policy_regimes.csv")
    policy["period"] = pd.PeriodIndex(policy["period"], freq="M")
    panel = panel.merge(labor, on="period", how="left").merge(policy, on="period", how="left")

    # Post-2020 Google Trends location terms genuinely had zero search volume earlier
    panel["imm_location"] = panel["imm_location"].fillna(0)
    panel["us_imm_location"] = panel["us_imm_location"].fillna(0)

    start_p = pd.Period(start, freq="M")
    panel = panel[(panel["isocode"].isin(selected)) & (panel["period"] >= start_p)].reset_index(drop=True)

    panel["incidence_y"] = incidence_target(panel, stress_col="stress", horizon=horizon)
    return panel


def _history_block(stress: pd.Series, group: pd.Series) -> pd.DataFrame:
    """AR memory features: rolling means + since-counters per country."""
    out = pd.DataFrame(index=stress.index)
    for w in (1, 3, 6, 12, 24):
        out[f"stress_rm{w}"] = stress.groupby(group).transform(
            lambda s: s.shift(1).rolling(w, min_periods=1).mean()
        )

    def _since(x: pd.Series) -> pd.Series:
        vals = []
        last = -1
        for v in x.values:
            if pd.isna(v):
                vals.append(np.nan)
            elif v == 1:
                last = 0
                vals.append(0)
            elif last < 0:
                vals.append(1)
            else:
                last += 1
                vals.append(last)
        return pd.Series(vals, index=x.index)

    def _ongoing(x: pd.Series) -> pd.Series:
        vals = []
        run = 0
        for v in x.values:
            if pd.isna(v):
                vals.append(0)
                run = 0
            elif v == 1:
                run += 1
                vals.append(run)
            else:
                run = 0
                vals.append(0)
        return pd.Series(vals, index=x.index)

    out["stress_since"] = stress.groupby(group).transform(lambda s: _since(s.shift(1)))
    out["stress_ongoing"] = stress.groupby(group).transform(lambda s: _ongoing(s.shift(1)))
    return out.fillna(0)


def build_design_matrix(panel: pd.DataFrame) -> pd.DataFrame:
    """Full feature matrix with all blocks and the lags from METHODOLOGY §5.6."""
    df = panel.copy()
    iso = df["isocode"]
    g_iso = df.groupby("isocode")

    def lag(s: pd.Series, k: int) -> pd.Series:
        return s.groupby(iso).shift(k)

    imm_general_yoy = g_iso["imm_general"].pct_change(12).replace([np.inf, -np.inf], np.nan)
    imm_location_yoy = g_iso["imm_location"].pct_change(12).replace([np.inf, -np.inf], np.nan)
    us_imm_general_yoy = g_iso["us_imm_general"].pct_change(12).replace([np.inf, -np.inf], np.nan)
    us_imm_location_yoy = g_iso["us_imm_location"].pct_change(12).replace([np.inf, -np.inf], np.nan)

    hispanic_ue_diff = g_iso["hispanic_ue"].diff(12)
    construction_ue_diff = g_iso["construction_ue"].diff(12)
    leisure_ue_diff = g_iso["leisure_ue"].diff(12)

    feat = _history_block(df["stress"], iso)

    feat["imm_general_l2"] = lag(imm_general_yoy, 2)
    feat["imm_general_l6"] = lag(imm_general_yoy, 6)
    feat["imm_location_l2"] = lag(imm_location_yoy, 2)
    feat["us_imm_general_l1"] = lag(us_imm_general_yoy, 1)
    feat["us_imm_location_l1"] = lag(us_imm_location_yoy, 1)

    feat["hispanic_ue_l2"] = lag(hispanic_ue_diff, 2)
    feat["construction_ue_l2"] = lag(construction_ue_diff, 2)
    feat["leisure_ue_l2"] = lag(leisure_ue_diff, 2)

    feat["title42"] = df["title42"].astype(float)
    feat["chnv"] = df["chnv"].astype(float)
    feat["enforcement_2025"] = df["enforcement_2025"].astype(float)

    iso_dummies = pd.get_dummies(iso, prefix="iso", drop_first=True).astype(int)
    iso_dummies.index = feat.index
    feat = pd.concat([feat, iso_dummies], axis=1)
    return feat.fillna(0)


HISTORY_COLS = [
    "stress_rm1", "stress_rm3", "stress_rm6", "stress_rm12", "stress_rm24",
    "stress_since", "stress_ongoing",
]
LABOR_COLS = ["hispanic_ue_l2", "construction_ue_l2", "leisure_ue_l2"]
POLICY_COLS = ["title42", "chnv", "enforcement_2025"]
MIGRATION_COLS = [
    "imm_general_l2", "imm_general_l6", "imm_location_l2",
    "us_imm_general_l1", "us_imm_location_l1",
]


def make_ablations(design: pd.DataFrame) -> dict[str, list[str]]:
    iso_cols = [c for c in design.columns if c.startswith("iso_")]
    return {
        "H (history only)": HISTORY_COLS + iso_cols,
        "H + Labor + Policy": HISTORY_COLS + LABOR_COLS + POLICY_COLS + iso_cols,
        "H + Labor + Policy + Migration (full)":
            HISTORY_COLS + LABOR_COLS + POLICY_COLS + MIGRATION_COLS + iso_cols,
    }


def make_rf(random_state: int = 42) -> RandomForestClassifier:
    """Standard regularized RF — same hyperparameters across every fold.

    `class_weight="balanced"` upweights the minority (incidence=1) class so the
    Gini criterion treats false negatives proportionally to the class imbalance.
    With pooled base rate ~19%, balanced weights are ~5.2x for positives and
    ~0.62x for negatives. Standard treatment for imbalanced binary classification;
    typically improves AP at the cost of some absolute precision at high cutoffs.
    """
    return RandomForestClassifier(
        max_depth=4,
        min_samples_leaf=50,
        max_features=0.2,
        class_weight="balanced",
        n_jobs=-1,
        random_state=random_state,
    )


def naive_persistence_predict(panel: pd.DataFrame, stress_col: str = "stress") -> pd.Series:
    """Naive baseline: P(onset in next h months) = current stress flag.

    Justification: if you're currently in a stress month, you're either still in
    a spell or just exited one — both are short-horizon predictors of "stress
    nearby." Persistence-of-state is the simplest defensible non-trivial floor.
    """
    return panel[stress_col].fillna(0).astype(float)


@dataclass
class EvalResult:
    auc: float
    ap: float
    base_rate: float
    n: int
    y: np.ndarray = field(repr=False)
    p: np.ndarray = field(repr=False)
    fpr: np.ndarray = field(repr=False)
    tpr: np.ndarray = field(repr=False)
    precision: np.ndarray = field(repr=False)
    recall: np.ndarray = field(repr=False)


def evaluate(y_true: pd.Series, prob: pd.Series) -> EvalResult:
    idx = y_true.dropna().index.intersection(prob.dropna().index)
    y = y_true.loc[idx].astype(int).to_numpy()
    p = prob.loc[idx].to_numpy()
    fpr, tpr, _ = roc_curve(y, p)
    pr, rc, _ = precision_recall_curve(y, p)
    return EvalResult(
        auc=float(auc(fpr, tpr)),
        ap=float(average_precision_score(y, p)),
        base_rate=float(y.mean()),
        n=int(len(y)),
        y=y, p=p,
        fpr=fpr, tpr=tpr,
        precision=pr, recall=rc,
    )


def decision_cost_table(
    y: np.ndarray, p: np.ndarray, v_p: float = 1.0, v_d: float = 7.0
) -> tuple[pd.DataFrame, float]:
    grid = np.linspace(0.001, 0.999, 199)
    costs = np.empty_like(grid)
    for i, c in enumerate(grid):
        yb = (p > c).astype(int)
        fn = int(((yb == 0) & (y == 1)).sum())
        fp = int(((yb == 1) & (y == 0)).sum())
        tp = int(((yb == 1) & (y == 1)).sum())
        costs[i] = (v_d * fn + v_p * fp + v_p * tp) / len(y)
    c_star = float(grid[int(np.argmin(costs))])

    def _metrics(cutoff: float, name: str) -> dict:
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
            "fn": fn, "fp": fp,
            "expected_cost": round((v_d * fn + v_p * fp + v_p * tp) / len(y), 3),
        }

    fpr, tpr, thr = roc_curve(y, p)
    youden = float(thr[int(np.argmax(tpr - fpr))])

    table = pd.DataFrame([
        _metrics(c_star, "optimal c*"),
        _metrics(0.5, "default c=0.5"),
        _metrics(youden, "Youden J"),
    ])
    return table, c_star
