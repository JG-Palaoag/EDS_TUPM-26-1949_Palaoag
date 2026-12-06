"""Stages 1-2: load and standardise."""
from pathlib import Path

import numpy as np
import pandas as pd

from .errors import PipelineError


def load_dataset(path, required_columns):
    """Stage 1 - read the approved dataset and verify required columns exist."""
    path = Path(path)
    if not path.exists():
        raise PipelineError(
            f"Dataset file not found: {path}. Download it as described in the README "
            f"and place it at this location."
        )
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise PipelineError(f"Dataset file is empty: {path.name}")
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise PipelineError(f"Dataset file could not be parsed as CSV: {exc}")
    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        raise PipelineError(f"Required column(s) missing from dataset: {', '.join(missing)}")
    if df.empty:
        raise PipelineError("Dataset contains a header but no rows.")
    return df


def standardize(df, cfg):
    """Stage 2 - convert numeric/date fields, compute derived variables; record conversion failures.
    Failed conversions become missing (NaN) and are counted - never silently replaced by zero."""
    df = df.copy()
    failures = {}
    derived_cols = {d["column"] for d in cfg.get("derived", [])}
    raw_numeric = list(cfg.get("numeric_columns", [])) + [
        v["column"] for v in cfg["variables"] if v["column"] not in derived_cols]
    for col in dict.fromkeys(raw_numeric):
        if col not in df.columns:
            raise PipelineError(f"Numeric column '{col}' not found in dataset.")
        already_missing = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        failures[col] = int(df[col].isna().sum()) - already_missing
    for d in cfg.get("derived", []):
        if d["method"] == "magnitude":
            df[d["column"]] = np.sqrt(sum(df[c].astype(float) ** 2 for c in d["from"]))
        elif d["method"] == "difference":
            df[d["column"]] = df[d["from"][0]].astype(float) - df[d["from"][1]].astype(float)
        else:
            raise PipelineError(f"Unknown derived-variable method '{d['method']}'.")
    # documented unit conversion (raw counts -> physical units); the raw file is never modified
    for v in cfg["variables"]:
        if v.get("scale") not in (None, 1):
            df[v["column"]] = df[v["column"]] * v["scale"]
    date_col = cfg.get("date_column")
    if date_col:
        before = int(df[date_col].isna().sum())
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        failures[date_col] = int(df[date_col].isna().sum()) - before
    return df, failures
