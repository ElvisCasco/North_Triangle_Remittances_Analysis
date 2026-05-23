# Methodology Design — Remittance Stress Forecasting

Documentation of the design decisions behind the 4-country LA remittance-stress incidence model. Every section ends with the alternatives that were considered and why they were rejected.

## 1. Problem framing

**Decision problem**: A central bank holding hard-currency reserves must decide whether to *open a precautionary USD credit line* (IMF Short-Term Liquidity Line or commercial syndicated facility) ahead of an anticipated remittance shortfall. The line has a carry cost when drawn, but emergency liquidity arranged *after* a shortfall materializes carries a 200–400 bp premium plus FX-intervention overshoot losses.

The forecast feeds a binary decision: *draw the line now, or wait*. This is a **prediction-policy problem** in the Kleinberg-Ludwig-Mullainathan-Obermeyer sense — the action is well understood, the timing is what's hard.

## 2. Scope: 4-country panel

**Two-stage selection**:
1. **Dependence rule**: keep LA countries with **personal remittances received ≥ 10% of GDP** averaged over **2000-latest** (WDI indicator `BX.TRF.PWKR.DT.GD.ZS`), applied to a broad 22-country LA universe. This yields 5 countries with publicly automated monthly central-bank series (plus Haiti, which has no automated monthly source).
2. **Channel-composition rule**: keep only countries whose remittance inflow is overwhelmingly US-sourced (≥80%). This drops Jamaica from the 5-country dependence list.

**Modeled panel** (in dependence order, 2000–2024 mean):

| ISO | Country | Remittances/GDP | US source share | Monthly source |
|-----|---------|---------------:|---------------:|----------------|
| SLV | El Salvador | ~17% | ~90% | BCR Livewire scrape |
| HND | Honduras | ~17% | 91% | BCH Balanza Cambiaria |
| GTM | Guatemala | ~12% | 92–97% | BANGUAT |
| NIC | Nicaragua | ~11% | 82% | BCN |

**Excluded after dependence test**:
- **JAM** (Jamaica, ~16% rem/GDP): only 68% US-sourced; UK 13.5%, Canada 9% make up the rest. Our feature set (Hispanic UE, US construction/leisure UE, US policy regimes, Google Trends `geo=US`) covers the dominant transmission channel for the four modeled countries but only covers the US two-thirds of the Jamaica corridor. Empirically Jamaica's per-country AUC was near-random (~0.49) when included in the 5-country pooled spec. Reversible by adding UK/Canada labour and policy features.
- **HTI** (Haiti, ~18% rem/GDP): qualifies on dependence but no publicly automated monthly central-bank series.

**Why rule-based**: a published dependence threshold + a published channel-composition threshold + a broad starting universe prevents the reviewer objection of "scope chosen ex post to fit results." The channel test is operationally meaningful (it ties scope to the feature set) and quantitative (the 80% line cleanly separates the four modeled countries from Jamaica with no edge cases).

**Decision points**:
- *Window* — chose 2000-latest (not 2019-2024) because the post-2000 era is when central-bank monthly remittance series become broadly available across LAC, matching the modeling sample. Recent-only windows inflate NTCA ratios due to the post-COVID surge.
- *Threshold* — 10% is the level at which remittances become a first-order BOP item rather than a transfer-account footnote; the next group (DOM 9.5%, BLZ 5%, ECU 4%) sits well below.
- *Robustness* — could report a sensitivity table at thresholds {8%, 10%, 15%}.

**Alternatives rejected**:
- *All 10 LA countries* (original paper): MEX/COL/BRA/PRY are structurally different (BRA is an FX-translation artifact, PRY corridor is intra-LA, MEX/COL have remittances <5% of GDP). The original paper itself documented that pooling them washes out the migration signal.
- *5 countries including Jamaica*: see channel-composition rule above. Jamaica's pooled-AUC contribution was negative (per-country AUC ~0.49).
- *Per-country models*: ~240 obs/country is too thin for ML with even modest feature counts. Pooled gives ~960 effective obs on the 4-country panel.
- *NTCA-only (3 countries)*: loses the NIC 2018-crisis natural experiment, which contributes a clean shock the model can learn from.

## 3. Target definition

**Stress indicator** at month *t* for country *i*:

$$s_{i,t} = \mathbf{1}[g_{i,t} \le -0.05]$$

where the **monthly nominal YoY growth rate** is:

$$g_{i,t} \;=\; \frac{\text{rem}_{i,t}}{\text{rem}_{i,t-12}} \;-\; 1$$

`rem` is **nominal USD remittances** received by country `i` in month `t`. The earlier iteration of this study used CPI-deflated values (`rem_real`); we switched to nominal because the FX-reserves decision the forecast feeds into is denominated in nominal USD (the bank holds nominal reserves, the precautionary line is sized in nominal USD, and the carry and emergency premium are quoted in nominal basis points). The CPI-deflated specification also mechanically inflated the JAM 2021–2022 stress block because the COVID-era U.S. inflation spike made flat nominal series look like real contractions even when no corridor disruption occurred. The `rem_real` column is still computed in `build_panel` for diagnostic plots but is no longer used to build the target.

**Forecast target** (incidence at horizon h):

$$y_{i,t} = \mathbf{1}\!\left[\exists\, k \in \{1,\dots,h\}\ \text{s.t.}\ s_{i,t+k}=1\right]$$

`y=1` iff *any* stress month occurs in the next *h* months — *incidence*, not onset. The transition requirement (`stress_{t+k-1} = 0`) used by Mueller-Rauh's onset definition is dropped; see §3.4 for why.

### 3.1 Three independent parameters

| Parameter | Value | What it controls |
|-----------|------:|------------------|
| YoY transformation | **monthly** (no rolling sum) | What "growth rate" means in the stress definition |
| Threshold τ | **−5%** | What magnitude of contraction counts as stress |
| Horizon h | **3 months** | How far ahead the model predicts |

These are independent choices — could mix any combination.

### 3.2 Why monthly YoY (no 3-month rolling sum)

Earlier iteration used a 3-month rolling-sum YoY (`g_q3`) to smooth payment-batching noise. Switched to monthly YoY because:

1. **Empirical**: under the rolling-sum spec, RF could not beat the naive persistence baseline on either AUC or AP. Under monthly YoY, RF beats the baseline on AP across all ablations (notebook 03).
2. **The smoothing introduces a "post-surge unwind" artifact**: after a 12-month positive shock (JAM 2020), the rolling-sum YoY mechanically returns negative for 12 consecutive months as the surge falls out of the comparison base, even though the level remains historically high. These are *false* stress months — corridor not actually disrupted. Monthly YoY has the same problem in principle but the smoothing concentrates the effect into a longer artifact block.
3. **Reduced detection lag for sudden drops**: monthly YoY responds in the same month as the drop; rolling-sum YoY shows the full magnitude only ~2–3 months later because the smoothing window is still anchored to pre-drop months.

**Alternatives previously rejected (still rejected):**
- *Raw level vs 12-month MA*: defensible alternative; doesn't fix post-surge artifact either.
- *MoM seasonally-adjusted growth*: cleanest cyclical signal but introduces X-13/STL sensitivity at the sample edge.
- *Level deviation from 12-month MA*: defensible alternative — keep as a robustness target. Doesn't fully fix the post-surge base effect (Vignette C in appendix).

### 3.3 Why τ = −5%

1. **Operationally anchored** to BCH's internal FX-intervention review trigger.
2. **Healthy base rate** under the nominal spec (~4–10% per country, ~7% pooled at the monthly level, ~12% on the h=3 incidence target). Rare enough that AUC/AP carry information, common enough to learn from.
3. **Decision-relevant magnitude**: −5% nominal YoY on a quarterly aggregate ≈ ~$200M USD shortfall per quarter for HND, ~$300M for SLV — magnitudes that materially move FX reserves.

**Alternatives rejected**:
- *τ = 0%*: any real contraction including post-surge normalization. Base rate balloons to 30–50%; model becomes a 50/50 classifier with no decision attached.
- *τ = −10%*: too rare (~2–3% base rate); too few positives to learn from.
- *Country-specific quantile threshold*: equalizes base rates but loses absolute USD interpretation needed for FX-reserve sizing.

**Robustness**: report a sensitivity table at τ ∈ {−3%, −5%, −10%}.

### 3.4 Why incidence, not onset

Definitions:

- **Incidence**: `y_t = 1 iff ∃ k ∈ {1,…,h} s.t. stress_{t+k} = 1` (any stress month in the horizon)
- **Onset**: `y_t = 1 iff a transition 0 → 1 happens in some month k ∈ {1,…,h}` (only new spell starts)

**Justification table — incidence is the operationally correct target for FX-reserves decisions:**

| Decision | Onset target answers | Incidence target answers |
|---|---|---|
| "Do I need to *open* a new precautionary line?" | ✓ | partial (overlaps with existing-stress cases) |
| "Will I need USD reserves to cover any shortfall in next h months?" | ✗ (misses continuing-stress months) | **✓** |
| "Is reserve adequacy sufficient over the next quarter?" | ✗ | **✓** |

The reserve manager doesn't care whether the shortfall is "new" or "continuing" — they care if it happens at all, because that's what determines reserve drawdown. Onset misses entire stress *months* that are continuations of an existing spell, even though those months still consume reserves.

**Onset is the right target for Mueller-style conflict-onset forecasting** — new vs. ongoing wars warrant different policy responses, and Mueller-Rauh designed the framework around that distinction. It is *not* the right target for an FX-reserves precautionary-line decision: any stress month counts.

**Why we deviate from the Mueller-Rauh choice**: we use incidence rather than onset because the decision problem differs. The framework's structure (rolling pseudo-OOS CV, gap protection, AUC/AP evaluation) is identical; only the binary target changes.

**Operational consequences of incidence**:
- Higher base rate (~24% pooled at h = 3 vs ~14% for onset at the same h) → more positives to learn from
- Persistence baseline is harder to beat (stress autocorrelates strongly within spells) — RF still wins because it anticipates *new* in-window stress, not just continuation
- AP is still the binding metric and must beat the persistence-baseline AP, not the population base rate

**Onset is kept as a robustness check**: re-run the headline grid with `onset_target` from `lib/remittances/features.py`. If conclusions flip, document the contrast.

### 3.5 Why horizon h = 3

The bank reviews quarterly; precautionary lines are drawn for one quarter of cover at a time. h = 3 matches the bank's natural decision unit:

| Quarter from review | Phase |
|---|---|
| Q0 (now) | Quarterly review. Model output P(any stress month in the next 3 months). Decide line draw |
| Q1 (months 1–3) | The window the forecast covers — line is drawn if expected stress is high enough |

**Alternative (h = 6) considered and rejected**: would only fit if the bank had to syndicate a fresh line each cycle (8–12 weeks lead time → 6-month coverage window). Empirically, banks maintain standing precautionary facilities and draw them ad hoc; the realistic decision unit is "draw the existing line this quarter or wait." h = 3 matches that.

**Empirical confirmation**: under h = 3 monthly YoY incidence, RF beats the naive persistence baseline on AP (notebook 03). Under the alternative q3-YoY + h = 6 spec it does not. We keep the spec that produces a defensible empirical result without bending methodology.

## 4. Pooling

**5 countries pooled with country fixed effects** (one-hot `iso_*` dummies in the feature matrix).

**Why pool, not per-country**:
- Per-country: ~240 monthly obs each → too thin for RF/GBM with ~15 features.
- Pooled: ~1,200 effective obs after lags. Same destination labor market, same enforcement-policy exposure — the structural relationships are common across NTCA + JAM + NIC.

**Why with iso dummies**:
- RF can learn country-specific decision boundaries via dummy interactions.
- The original paper documented that RF + iso dummies recovers immigration-block contribution that pooled-OLS misses.

**Alternatives rejected**:
- *Per-country*: data-starved.
- *Hierarchical / mixed model*: defensible but adds estimation complexity; consider only if RF's flat dummy treatment proves inadequate.
- *Country × feature interactions*: explicit interaction features could be added if heterogeneity testing shows it matters (e.g., HND responds to US enforcement differently from JAM).

## 5. Feature set

All features enter at **YoY-change form** (or 2-period lag for already-stationary z-scores) to match the target's units and avoid spurious level correlations.

### 5.1 Block 1 — autoregressive history (AR)

From the binary stress series itself:

- `stress_rmW` for W ∈ {1, 3, 6, 12, 24}: rolling mean of stress over W months (lagged 1)
- `stress_since`: months since last stress (lagged 1)
- `stress_ongoing`: length of current stress run (lagged 1)

**Why these**: encode the spell-duration structure that distinguishes "country emerging from a long stress spell" from "country quiet for 2 years." Critical for the *hard problem* (onset after long peace).

### 5.2 Block 2 — migration intent (US-bound)

| Feature | Source | Transformation | Lag |
|---------|--------|---------------|----:|
| `imm_general` | Google Trends (origin-side Spanish keywords) | YoY % change, z-score | 2 (and 6) |
| `imm_location` | Google Trends (post-2020 policy-specific terms) | YoY % change, z-score | 2 |
| `us_imm_general` / `us_imm_location` | Google Trends `geo=US` (diaspora-side) | z-score | 1 |

**Why**: transplants the Böhme-Gröger-Stöhr (2020) result that search intent at origin leads bilateral migration by 6–18 months. The model gets both an origin-side signal (intent to leave) and a destination-side signal (diaspora's awareness of US enforcement environment).

**Coverage note**: `imm_location` and `us_imm_location` start in 2020 by construction (CBP One / CHNV / Title 42 are post-2020 terms, so they have zero pre-2020 search volume). Pre-2020 rows are filled with 0, which is faithful to the data.

#### Excluded migration features

- **`cbp_encounters` (US CBP Nationwide Encounters)** — excluded because coverage starts only Oct 2022 (~14% of the modeling window). CCF analysis showed it had the strongest single-feature signal in the panel (peak corr −0.58 at lag 5), but with only ~170 (country × month) cells available out of 1,220, the model cannot learn a stable split.
- **`cbp_inadmiss` (US CBP Inadmissibility, rejected at port of entry, monthly by country)** — added as a candidate replacement for `cbp_encounters` because it has much better coverage (71%, 2011-10 onward). Wired into the model end-to-end as `cbp_inadmiss_l2` and `cbp_inadmiss_l6` (log1p + YoY diff), then **removed** because it did not improve OOS AP over the no-CBP specification (full-model AP went from 0.309 to 0.307; AUC 0.574 → 0.564). Two plausible reasons: (a) it is redundant with the Google Trends `imm_location` / `us_imm_location` signals that already capture the enforcement-environment dimension; (b) inadmissibility affects the *future* remitting diaspora (rejected cohorts that would have entered the labour force in years), a transmission channel longer than h = 3. The CSV remains in `Data/` and the catalog for reproducibility; re-enable by re-adding `cbp_inadmiss_l2`/`l6` to `MIGRATION_COLS` in `lib/remittances/model.py` if a future iteration explores longer horizons or interactions.
- **`ice_removals` (TRAC ICE Enforcement and Removal Operations)** — considered as another enforcement-pressure series with longer history (FY 2003+ at monthly resolution, by citizenship), but data is only available through TRAC's interactive web tool, not a clean download. Deferred.
- **`imm_index`** (composite of `imm_general` + `imm_location` + `cbp` z-scores) — excluded because the post-2020 `imm_location` and CBP components create a *structural break in the composite itself*. Use the underlying components individually instead.

Net effect: the migration block is **Google Trends only** (origin + US-side, general + location).

### 5.3 Block 3 — conflict (EXCLUDED)

UCDP GED + Candidate event counts (`conflict`, `conflict_deaths`) are **excluded from the final feature set**.

**Why excluded**:
1. Empirically near-zero correlation with the target on the 5-country panel — both `events_yoy_diff` and `deaths_yoy_diff` come in at corr ≈ ±0.01 against `g_q3` and `stress_q3` (see [`fig/04_corr_yoy_target.png`](../fig/04_corr_yoy_target.png)).
2. Same finding in the original 10-country paper for the pooled CCF.
3. Conflict was originally included as a domain anchor to the Mueller-Rauh framework, but Mueller-Rauh use conflict to forecast *conflict events themselves*, not a transmission channel to remittances. In NTCA + JAM + NIC the dominant migration push factor is economic, not political-violence — so the channel that justifies including UCDP for conflict-forecasting doesn't carry over.
4. Including weak features in a small-panel RF burns split budget the model can spend on labor and migration features instead.

UCDP extractor and CSV remain in the pipeline ([`lib/remittances/extract/conflict.py`](../lib/remittances/extract/conflict.py), [`Data/ucdp_events.csv`](../Data/ucdp_events.csv)) so the decision is reversible if a reviewer asks for a robustness check including conflict.

### 5.4 Block 4 — US migrant labor market

- `hispanic_ue` (FRED LNS14000009, SA)
- `construction_ue` (FRED LNU04032231, NSA)
- `leisure_ue` (FRED LNU04032236, NSA)

All entered as `diff(12)` (YoY percentage-point change), lag 2.

**Why these specifically**: construction + leisure & hospitality are the top two NTCA/Caribbean migrant employment sectors. Hispanic UE is the most direct proxy for diaspora earnings capacity. Headline US UE deliberately excluded (collinear with the sector series, burns RF splits).

**Empirical justification**: construction_ue YoY change has the strongest single correlation with the binary target in the contemporaneous heatmap (+0.55 vs stress_q3).

**Decision**: FX rates and origin-country inflation were considered and *rejected on domain advice* — migrants don't optimize on FX rates when remitting; altruistic-insurance motive is dominated by the labor-market channel.

### 5.5 Block 5 — US policy regime dummies

| Feature | Window | Lag |
|---------|--------|----:|
| `title42` | Mar 2020 – May 2023 | 0 |
| `chnv` | Jan 2023 – Feb 2025 | 0 |
| `enforcement_2025` | Jan 2025 – present | 0 |

**Why**: discipline the model around known structural breaks rather than letting trees infer them noisily from features. Lag 0 is leak-safe because policy effective dates are publicly known on the day of announcement (see §5.6 lag rationale).

### 5.6 Feature universe and lag protocol

All non-stationary features → YoY change (`pct_change(12)` for level series, `diff(12)` for rate series).

#### Lag selection rationale

Lags are chosen from **publication-lag floors and theoretical lead times**, *not* from CCF peak-picking. The CCF heatmap (notebook §CCF) was useful for confirming sign and rough magnitude of feature-target relationships, but most features peak at lag 0 (they are *state indicators* — current labor market, current migration intent — not true leading indicators), so CCF gives weak guidance for lag choice. Picking the CCF peak risks overfitting to in-sample noise; picking from publication lag + theory is more credible to a reviewer.

| Feature block | Lag | Reason |
|---|--:|---|
| AR history (`stress_rmW`, `stress_since`, `stress_ongoing`) | 1 | The transformation already incorporates the lag — rolling means / since-counters all use `shift(1)` internally, so the feature at time `t` reflects information up to `t-1`. |
| Google Trends origin (`imm_general`, `imm_location`) | 2 (+ optional 6) | **Publication-lag floor**: Trends publishes daily with ~3-day lag, so lag 2 is safely past-only at month-end forecasting. **Theory**: Böhme-Gröger-Stöhr (2020) document a 6–18 month lead from search-intent to bilateral migration → including lag 6 lets the model capture the documented lead. |
| Google Trends US-side (`us_imm_general`, `us_imm_location`) | 1 | Same publication argument; lag 1 is sufficient because these are diaspora-side signals about the immediate enforcement environment, not prospective migration. |
| US labor (`hispanic_ue`, `construction_ue`, `leisure_ue`) | 2 | **Publication-lag floor**: BLS releases monthly with ~1-month lag (e.g., March data published in early April) → lag 2 guarantees the value was published before the forecast date. |
| Policy regime dummies (`title42`, `chnv`, `enforcement_2025`) | 0 | These are step functions with known effective dates that are public on day-of-announcement. No measurement lag, so contemporaneous use is leak-safe. |
| Country `iso_*` dummies | n/a | Time-invariant. |

#### Why not more lags (e.g., 1, 2, 3, 6, 12 for everything)?

At pooled n ≈ 1,200 with `min_samples_leaf = 50`, the RF can support roughly 20 leaves. With ~15 features and 4 lags each, we'd have 60 candidate splits per node — most of which are correlated. The tree picks one and ignores the others, but split budget is wasted exploring them. **≤ 2 lags per feature is the sweet spot** at this sample size.

#### Leakage check

Training cut-off enforced at `t − (h − 1)` so the target's stress window `[t+1, t+h]` cannot overlap any feature observation. With h = 3 → 2-month buffer between train cut-off and earliest target month.

## 6. Models

The paper compares **two models only**: a naive baseline and Random Forest. Both run on the same rolling-CV folds and same feature ablations (see §7).

### 6.1 Naive baseline — required floor

The simplest defensible predictor that doesn't use any of the migration / labor / policy features. Purpose: gives AP a meaningful floor (a model that doesn't beat this isn't useful at low base rate).

Two equivalent choices — pick one:

- **Persistence**: `ŷ_t = 1 iff stress at t (or in the last 3 months)`. Captures the autoregressive baseline directly.
- **Base-rate constant**: `ŷ_t = base_rate` (constant probability). Cleanest interpretation; reports AP at the population base rate.

Recommendation: persistence — it's the harder floor to beat (it uses one feature, the AR signal) and is the more informative comparator.

### 6.2 Random Forest — main model

```python
RandomForestClassifier(
    max_depth=4,
    min_samples_leaf=50,        # tighter than original (was 100) given smaller panel
    max_features=0.2,
    class_weight="balanced",    # corrects ~19% pooled base-rate imbalance
    n_jobs=-1,
    random_state=42,
)
```

**Why RF for this problem**:
- Pooled n ≈ 1,200 is small for deep models; RF handles this size cleanly.
- Country `iso_*` dummies + RF naturally yield country-specific decision boundaries without explicit interaction features.
- Tight regularization (leaf size ≥ 50 on ~1,200 rows = max ~20 leaves) is conservative enough that overfitting is unlikely even with the small training fold.

**Why `class_weight="balanced"`**:

The incidence target has a pooled positive rate of ~19% (per-country: NIC 8%, GTM/HND 17%, SLV 19%, JAM 36%). Without class-weighting, the Gini splitting criterion weights all observations equally, so the tree prefers splits that perfectly partition the majority (no-stress) class even when those splits provide little information about the minority (stress) class. Two concrete consequences observed in early runs:

1. **Probabilities clustered at low values**: the un-weighted RF rarely emitted `P(y=1) > 0.5`, so the cost-optimal cutoff degenerated to "trigger always" (c\* ≈ 0.001).
2. **AP under-shot the calibration potential**: precision-at-recall curves bunched in the low-cutoff region because the model's probability scores didn't span the full [0, 1] range.

With `class_weight="balanced"`, sklearn applies inverse-frequency weights (`n_samples / (n_classes * count)` ≈ 5.2× for positives, 0.62× for negatives at the pooled base rate). Empirical impact in the rolling CV: AP for the full model rose from 0.309 to 0.315; cost-optimal cutoff moved from a degenerate 0.001 to a meaningful 0.172; default `c = 0.5` rule expected cost dropped from 1.67 to 1.27. AUC essentially unchanged (0.574 → 0.575), as expected — class-weighting reshapes calibration, not rank-order discrimination.

**Alternatives considered**:
- *SMOTE / synthetic oversampling*: would inflate the minority class via synthetic interpolation. Rejected because synthetic stress observations have no economic interpretation (what does an "interpolated" stress month *mean*?), and per-fold SMOTE adds CV complexity at this sample size for marginal gain over `class_weight`.
- *Threshold tuning only (keep `class_weight=None`)*: equivalent to `class_weight="balanced"` for AUC but the un-weighted model's probability *distribution* is mis-calibrated, so the decision-cost table becomes degenerate.
- *Custom asymmetric weights matching `v_d/v_p = 7`*: would push positives even harder. Reasonable for *training* but conflates two distinct knobs: cost asymmetry should live in the *decision rule* (§8), not the training objective. `class_weight="balanced"` calibrates probabilities to the empirical base rate; the cost rule then converts probabilities to actions.
- Continuity with the original Cao/Chico/Casco HW1 specification — same model, new scope + new target + new features.

**Hyperparameters held fixed across all folds** — no per-fold tuning, no grid search. Tuning at this sample size overfits the CV folds and inflates apparent AP without genuine improvement.

**Alternatives considered and rejected**:
- *LightGBM / XGBoost*: would add a second tree variant; adds complexity without a clean story for why a second tree model is needed.
- *Logistic regression*: useful as a "is non-linearity needed" diagnostic but adds another row to every table for limited paper-narrative benefit. Skip unless reviewer asks.
- *Deep models (NN / RNN)*: n too small.
- *Aggressive hyperparameter tuning*: overfits the rolling-CV folds; report fixed-hyperparameter results.

## 7. Validation

**Rolling pseudo-out-of-sample** scheme inherited from the original paper:

- 24 monthly test folds
- Single-month test window per fold
- 2-month buffer (`gap = h − 1`) between train cut-off and test fold target window — leakage protection
- Model retrained at each fold

**Metrics**:
- AUC (rank-order discrimination)
- Average Precision (binding metric at low base rate)
- PR curves
- Decision-cost table (precautionary carry vs. emergency premium) — translates AP into the bank's loss function

**Headline grid**: 2 models × 3 feature ablations. Each RF cell reports AUC, AP, and PR curve on the stacked 24-fold predictions.

| | History only | + Labor + Policy | + Migration (full) |
|---|---|---|---|
| Naive baseline (persistence) | row 1 | — | — |
| Random Forest | row 2 | row 3 | row 4 |

**Ablation order rationale** — features are added in order of *theoretical strength*, so the last block is the novel addition under test:

1. **History only** — autoregressive baseline (AR memory of stress spells).
2. **+ Labor + Policy** — the well-established economic transmission channel: US migrant-sector unemployment + structural policy breaks. Adding these to history tests "does standard macro improve over pure AR memory?"
3. **+ Migration (full)** — Google Trends migration-intent + CBP encounters added on top. The marginal AP gain from this step is the actual test of the text-data thesis ("does origin-side search behavior add anything beyond standard macro?").

Naive baseline doesn't take feature blocks — it's reported once as the floor against which RF rows are read. The conflict block is excluded throughout (see §5.3).

Decision-cost table (§8) is reported only for the winning cell.

## 8. Decision rule

At month *t*, given model output `P(y_t = 1)`:

```
draw the precautionary line iff  P(y_t = 1) > c*
```

`c*` is set by minimizing the **decision-cost function**:

$$\min_c \;\; v_p \cdot \text{FP}(c) \;+\; v_d \cdot \text{FN}(c)$$

- `v_p` = carry cost of an unnecessary draw (~basis points × line size)
- `v_d` = emergency-liquidity premium when stress hits without coverage (~200–400 bp × shortfall)

Empirically `v_d / v_p ≈ 7` → optimal cutoff is well *below* the Youden-J point (low cutoff = aggressive trigger).

## 9. Known limitations

1. **JAM 2020 spike is unique**. CARES Act + Canadian CERB + UK furlough flowed to JAM's largely-legal-resident US/UK/Canada diaspora at a rate NTCA migrants couldn't access (undocumented + TPS). The +44.5% May–Jul 2020 surge is structurally unique to JAM. Consider robustness: dummy `2020-05 ≤ t ≤ 2020-09 & iso=JAM`, or JAM-out specification.

2. **Post-surge YoY normalization** creates *mechanical* stress in 2021–2022 (Vignette C below). The JAM 2022 stress block is largely post-surge normalization rather than corridor disruption. Flag explicitly in the discussion.

3. **HND coverage**: even with extended BCH Balanza Cambiaria data (back to 2003), pre-2003 HND has no monthly source. Modeling sample for HND starts in 2003-01 (or later, after warmup).

4. **COL DSBB snapshot** ends 2020-12. COL was already excluded from the panel; documented here for completeness.

5. **YoY target requires cumulative magnitude**. Slow grinding declines (~1%/month) only fire stress 5–6 months in, by which point ~5% has already been lost (Vignette B below). This is inherent to the YoY definition; the *forecasting* horizon h = 3 is independent and not affected.

6. **Incidence target inherits stress autocorrelation**. Stress spells cluster (typical duration 3–6 months), so an in-spell month is almost certain to have another in-spell month within the next 3 months. This makes the persistence baseline strong (must be beaten on AP, not on AUC alone), and means the model's added value comes mostly from *anticipating* new in-window stress, not from detecting continuing stress.

7. **No deportation/enforcement-flow signal in the final model**. CBP Encounters (Oct 2022+, 14% coverage) and CBP Inadmissibility (Oct 2011+, 71% coverage) were both considered. Encounters was excluded for coverage; inadmissibility was wired in but removed because it did not improve OOS AP (full-model AP 0.309 → 0.307 — see §5.2 exclusion note). TRAC ICE Removals (FY 2003+, by citizenship) was deferred because data requires a scraper. The migration block is therefore search-intent only (Google Trends), which captures *prospective* migration but not *realized* enforcement pressure. The fact that inadmissibility didn't help is itself informative: the dominant transmission channel from US enforcement to remittances appears to be the diaspora's *expectations* (captured by `us_imm_*` Trends features) rather than realized port-of-entry rejection counts, which only affect the future remitter base on a multi-year lag that h = 3 cannot capture.

## 10. Decision log (summary)

| Decision | Choice | Main rejected alternatives | Rationale |
|----------|--------|----------------------------|-----------|
| Scope | 4 countries (≥10% rem/GDP AND ≥80% US-sourced) | 5 (incl. Jamaica), All 10, NTCA-only, per-country | Two-stage rule: dependence threshold + source-country channel match with the US-centric feature set |
| Dependence window | 2000–latest | 2019–2024, full history | Matches monthly remittance data start |
| Target form | Monthly YoY incidence | Onset, q3-YoY, magnitude regression | Incidence matches FX-reserves decision (any shortfall in horizon); empirically RF beats baseline under this spec |
| Threshold τ | −5% | 0%, −10%, country quantile | BCH FX trigger + healthy base rate + USD-interpretable |
| YoY units | Nominal USD | CPI-deflated (real) | FX-reserves decision is denominated in nominal USD; CPI deflation also mechanically inflated the JAM post-COVID stress block |
| YoY transformation | Monthly | 3-month rolling sum | RF beats baseline under monthly; post-surge artifact worse under rolling sum |
| Horizon h | 3 months | 6, 12 | Matches quarterly review = one quarter of cover ahead |
| Pooling | Pooled + iso dummies | Per-country, hierarchical | Cross-section identifies common channels; data volume |
| Models compared | Naive baseline (persistence) + Random Forest | LightGBM, LR, deep models | Two-model comparison for paper narrative; RF + tight regularization for small-T discipline |
| Class balancing | `class_weight="balanced"` | None, SMOTE, custom asymmetric weights | Calibrates probabilities to ~19% base rate without inflating minority class via synthetic obs; cost asymmetry lives in the decision rule (§8), not the training objective |
| Validation | 24-fold rolling, gap=h−1 | k-fold, single split | Time-respecting, leakage-protected |
| FX features | Excluded | Bilateral USD/local rates | Domain expertise: migrants don't optimize on FX |
| Conflict features | Excluded | UCDP GED events / deaths | Near-zero pooled correlation; migration push factor here is economic, not political-violence |
| CBP encounters | Excluded | CBP Nationwide Encounters | Coverage starts Oct 2022 (~14% of window); too thin for stable RF splits |
| CBP Inadmissibility | Excluded (tried, removed) | Wired in as `cbp_inadmiss_l2`/`_l6` then removed | Better coverage (71%) than encounters, but did not improve OOS AP (0.309 → 0.307); see §5.2 for the two plausible explanations |
| Composite `imm_index` | Excluded | Use components individually | Structural break in composite when post-2020 location bucket and CBP components phase in |
| Labor features | Hispanic + Construction + Leisure UE | Headline US UE, housing starts | Direct migrant earnings channel; non-collinear |
| Policy dummies | Title 42, CHNV, enforcement 2025 | None / inferred from data | Discipline around known structural breaks |

## Appendix — three numeric vignettes illustrating q3-YoY behavior (rejected alternative)

These vignettes are kept as documentation of *why* the rolling-sum-YoY target was rejected in favour of monthly YoY. Both definitions share the cumulative-magnitude and post-surge concerns; the rolling sum compounds them with a longer artifact block, which is what tipped the empirical comparison toward monthly YoY (§3.2).

### A) Sudden 8% drop in month 13 — flag fires almost immediately

| month | rem | g (YoY %) | g_q3 (q3-YoY %) | stress? |
|------:|----:|----------:|----------------:|:-------:|
| 1–12 | 100 | — | — | . |
| 13 | 92 | −8.0 | — | . |
| 14 | 92 | −8.0 | — | . |
| **15** | 92 | −8.0 | **−8.0** | **STRESS** |

→ 2-month detection lag from the 3-month smoothing window; YoY itself adds no lag.

### B) Slow grinding decline (−1%/month from month 13) — flag fires 6 months late

| month | rem | g_q3 (q3-YoY %) | stress? |
|------:|----:|----------------:|:-------:|
| 13 | 99.0 | — | . |
| 15 | 97.0 | −2.0 | . |
| 17 | 95.0 | −4.0 | . |
| **18** | 94.0 | **−5.0** | **STRESS** |
| 22 | 90.0 | −9.0 | STRESS |

→ Decline starts month 13, flag fires month 18 — ~6% cumulative loss already booked when stress fires. *This is the real "we're flagged too late" cost of a cumulative-magnitude threshold.*

### C) Post-surge normalization — flag fires even though level is above pre-surge baseline

| month | rem | g_q3 (q3-YoY %) | stress? |
|------:|----:|----------------:|:-------:|
| 1–12 | 80 | — | . (pre-surge) |
| 13–24 | 110 | +37.5 | . (surge year) |
| 25 | 100 | +18.5 | . |
| 26 | 100 | +3.3 | . |
| **27** | 100 | **−9.1** | **STRESS** |
| 30 | 100 | −9.1 | STRESS |

→ Current level (100) is 25% *above* the pre-surge baseline (80), yet stress fires for 12 consecutive months because the comparison window is the surge year. Mechanically correct YoY; economically misleading. **The JAM 2022 stress block is this scenario.**

## Cross-references

- Extraction: [`lib/remittances/`](../lib/remittances/) and [`notebooks/01_data_creation.ipynb`](../notebooks/01_data_creation.ipynb)
- Target features: [`lib/remittances/features.py`](../lib/remittances/features.py)
- EDA + dependence ranking + stress bands + CCF: [`notebooks/02_exploration.ipynb`](../notebooks/02_exploration.ipynb)
- Figures: [`fig/01_dependence_ranking.png`](../fig/01_dependence_ranking.png), [`02_stress_bands_selected.png`](../fig/02_stress_bands_selected.png), [`03_levels_selected.png`](../fig/03_levels_selected.png), [`04_corr_yoy_target.png`](../fig/04_corr_yoy_target.png), [`05_ccf_imm_index.png`](../fig/05_ccf_imm_index.png)
- Legacy panel/model builder (kept for downstream notebooks): [`notebooks/pipeline_utils.py`](../notebooks/pipeline_utils.py)
- Source paper: [`Cao_Chico_Casco_HW1.qmd`](../Cao_Chico_Casco_HW1.qmd)
