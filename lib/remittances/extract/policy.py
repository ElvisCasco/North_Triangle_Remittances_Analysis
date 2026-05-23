"""US migration-policy regime dummies, generated locally (no download).

Three step indicators over the panel period:

- `title42`           Mar 2020 – May 2023.  CDC Title 42 expulsions in force.
- `chnv`              Jan 2023 – Feb 2025.  CHNV humanitarian parole program
                      (Cuba/Haiti/Nicaragua/Venezuela), launched 5 Jan 2023,
                      paused by the second Trump administration in early 2025.
- `enforcement_2025`  Jan 2025 onward.      Escalation of ICE removal operations
                      following the 20 Jan 2025 inauguration.

CHNV and `enforcement_2025` overlap in Jan–Feb 2025, which is historically
correct: the program was nominally in force as the new enforcement posture
ramped up.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from remittances.constants import END, START

REGIMES = {
    "title42": ("2020-03", "2023-05"),
    "chnv": ("2023-01", "2025-02"),
    "enforcement_2025": ("2025-01", None),
}


def build_us_policy_regimes(data_dir: Path, overwrite: bool = False) -> Path:
    out = data_dir / "us_policy_regimes.csv"
    if out.exists() and not overwrite:
        return out
    periods = pd.period_range(START, END, freq="M")
    df = pd.DataFrame({"period": periods.astype(str)})
    for name, (start, end) in REGIMES.items():
        s = pd.Period(start, freq="M")
        e = pd.Period(end, freq="M") if end is not None else periods.max()
        flag = (periods >= s) & (periods <= e)
        df[name] = pd.Series(flag, dtype="int8")
    df.to_csv(out, index=False)
    return out
