"""Feature transformations on top of the panel.

`quarterly_yoy` implements the 3-month rolling-sum YoY growth rate used as
the stress driver:

    g_q3_{i,t} = sum(rem_real_{i, t-2..t}) / sum(rem_real_{i, t-14..t-12}) - 1

`stress_flag` applies the threshold (tau = -0.05 in the headline spec).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TAU = -0.05


def quarterly_yoy(
    panel: pd.DataFrame,
    value_col: str = "rem_real",
    group_col: str = "isocode",
    period_col: str = "period",
) -> pd.Series:
    """3-month rolling-sum YoY growth rate per country.

    Returns a Series aligned to `panel`'s row order. Country-month rows with
    fewer than 15 non-missing rolling-window inputs come back as NaN.
    """
    df = panel.sort_values([group_col, period_col])
    rolling_sum = (
        df.groupby(group_col)[value_col]
        .rolling(window=3, min_periods=3)
        .sum()
        .reset_index(level=0, drop=True)
    )
    lagged = rolling_sum.groupby(df[group_col]).shift(12)
    g = (rolling_sum / lagged) - 1.0
    g = g.replace([np.inf, -np.inf], np.nan)
    return g.reindex(panel.index)


def stress_flag(g: pd.Series, tau: float = TAU) -> pd.Series:
    """Binary stress indicator: 1 iff g <= tau, NaN where g is NaN."""
    out = pd.Series(np.where(g <= tau, 1, 0), index=g.index, dtype="float")
    out[g.isna()] = np.nan
    return out


def incidence_target(
    panel: pd.DataFrame,
    stress_col: str = "stress",
    horizon: int = 3,
    group_col: str = "isocode",
    period_col: str = "period",
) -> pd.Series:
    """Binary incidence target at horizon h.

    y_t = 1  iff  any stress_{t+k} = 1 for k in {1, ..., h}

    Returns NaN where the full forward window is not observable (end of sample)
    or where the stress series itself is NaN in the required forward positions.

    Incidence vs onset: incidence flags any stress month in the window;
    onset flags only the first month of a *new* spell (transitions 0 -> 1).
    For FX-reserves precautionary decisions the bank needs reserves to cover
    any shortfall in the horizon, not just new episodes, so incidence is the
    operationally correct target. See METHODOLOGY §3 for the justification.
    """
    df = panel.sort_values([group_col, period_col])
    stress = df[stress_col].astype(float)

    fwd_cols = [stress.groupby(df[group_col]).shift(-k) for k in range(1, horizon + 1)]
    fwd = pd.concat(fwd_cols, axis=1)
    target = fwd.max(axis=1)
    target[fwd.notna().sum(axis=1) < horizon] = np.nan
    return target.reindex(panel.index)


def onset_target(
    panel: pd.DataFrame,
    stress_col: str = "stress",
    horizon: int = 3,
    group_col: str = "isocode",
    period_col: str = "period",
) -> pd.Series:
    """Binary onset target at horizon h (kept for backwards compat / robustness checks).

    onset_t = 1  iff  stress_t = 1 AND stress_{t-1} = 0   (transition 0 -> 1)

    y_t = 1  iff  any onset_{t+k} = 1 for k in {1, ..., h}

    The headline model now uses `incidence_target`; this function remains
    available for robustness checks (e.g. re-running the grid against onset).
    """
    df = panel.sort_values([group_col, period_col])
    stress = df[stress_col].astype(float)
    prev = stress.groupby(df[group_col]).shift(1)
    onset = pd.Series(
        np.where((stress == 1) & (prev == 0), 1.0, 0.0),
        index=df.index,
    )
    onset[stress.isna() | prev.isna()] = np.nan

    fwd_cols = [onset.groupby(df[group_col]).shift(-k) for k in range(1, horizon + 1)]
    fwd = pd.concat(fwd_cols, axis=1)
    target = fwd.max(axis=1)
    target[fwd.notna().sum(axis=1) < horizon] = np.nan
    return target.reindex(panel.index)
