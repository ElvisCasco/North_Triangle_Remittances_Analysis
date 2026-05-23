# Remittances Final: Notebook Run Guide

This project is driven by four notebooks in `notebooks/`.

## What Gets Imported

The notebooks use a mixed import pattern:

- package modules from `lib/remittances`
- notebook-local helpers from `notebooks/pipeline_utils.py`

The first setup cell in each notebook adds both `lib` and `notebooks` to `sys.path`, so you do not need to install the package in editable mode for normal notebook runs.

## Prerequisites

- Python 3.11+
- VS Code with Jupyter extension, or Jupyter Lab/Notebook

Project dependencies are declared in `pyproject.toml`.

## Environment Setup

### Option A (recommended): use `uv`

```powershell
uv sync
```

### Option B: use existing `.venv`

```powershell
pip install -U pip
pip install -e .
```

If `pip install -e .` is not needed in your environment, you can skip it and just install dependencies from `pyproject.toml` manually.

## Launch Jupyter

From project root:

```powershell
jupyter lab
```

or in VS Code, open the folder and run notebooks directly.

Use the same Python environment as above for the notebook kernel.

## Execution Order

Run notebooks in this order:

1. `notebooks/01_data_creation.ipynb`
2. `notebooks/02_exploration.ipynb`
3. `notebooks/03_modeling.ipynb`
4. `notebooks/04_analysis.ipynb`

## What Each Notebook Produces

- `01_data_creation.ipynb`
  - downloads/builds core CSV inputs in `Data/`
  - validates panel construction

- `02_exploration.ipynb`
  - exploratory plots and descriptive diagnostics
  - outputs figures to `fig/`

- `03_modeling.ipynb`
  - model training and rolling validation
  - writes key outputs such as:
    - `Data/model_predictions.csv`
    - `Data/model_metrics.csv`
    - `Data/decision_table.csv`

- `04_analysis.ipynb`
  - reads model outputs (especially `Data/model_predictions.csv`)
  - builds decision and summary analysis figures/tables

## Data Notes

- Most workflows assume `Data/` exists at project root.
- `01_data_creation.ipynb` is idempotent for cached files.
- Source-specific extraction notes live in `Data/README.md`.

## Troubleshooting

### ImportError: `No module named remittances`

- Ensure you are using the notebook's setup cell.
- Confirm kernel points to the environment where dependencies are installed.
- Restart kernel and run all cells from top.

### Missing files in `Data/`

- Run `01_data_creation.ipynb` completely before other notebooks.

### `04_analysis.ipynb` fails due to missing predictions

- Run `03_modeling.ipynb` first to regenerate `Data/model_predictions.csv`.

## Reproducibility Tips

- Start from a clean kernel for each notebook.
- Run all cells in order.
- Do not mix environments between notebooks in the same run.
