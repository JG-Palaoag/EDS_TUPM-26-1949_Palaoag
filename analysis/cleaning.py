"""Stages 3-4: filter and clean."""
import numpy as np
import pandas as pd

from .errors import PipelineError

_OPS = {
    "in": lambda s, v: s.isin(v),
    "eq": lambda s, v: s == v,
    "between": lambda s, v: s.between(v[0], v[1]),
    "gte": lambda s, v: s >= v,
    "lte": lambda s, v: s <= v,
}


def apply_filters(df, filters):
    """Stage 3 - apply the approved unique filter; record rows retained after each condition."""
    steps = []
    out = df
    for f in filters:
        op = f["op"]
        if op not in _OPS:
            raise PipelineError(f"Unknown filter operation '{op}'.")
        if f["column"] not in out.columns:
            raise PipelineError(f"Filter column '{f['column']}' not found.")
        before = len(out)
        out = out[_OPS[op](out[f["column"]], f["value"])]
        steps.append({"condition": f"{f['column']} {op} {f['value']}", "note": f.get("note", ""),
                      "rows_before": before, "rows_after": len(out)})
    if out.empty:
        raise PipelineError("The approved filter retained 0 rows. Check the filter values.")
    return out.copy(), steps


def clean_data(df, cfg):
    """Stage 4 - duplicates, invalid-value flags, missing values. Original file is never modified."""
    summary = {"rows_in": len(df)}
    # genuine duplicate records
    subset = cfg.get("duplicate_subset")
    dup_mask = df.duplicated(subset=subset, keep="first")
    summary["duplicates_removed"] = int(dup_mask.sum())
    df = df[~dup_mask]

    # invalid values: flag (counted per column) then exclude
    invalid_counts, invalid_any = {}, pd.Series(False, index=df.index)
    for col, (lo, hi) in cfg.get("valid_ranges", {}).items():
        bad = pd.Series(False, index=df.index)
        if lo is not None:
            bad |= df[col] < lo
        if hi is not None:
            bad |= df[col] > hi
        invalid_counts[col] = int(bad.sum())
        invalid_any |= bad
    summary["invalid_flagged"] = invalid_counts
    summary["invalid_rows_excluded"] = int(invalid_any.sum())
    df = df[~invalid_any]

    # missing values (justified rule in cfg["missing_rule"])
    cols = [v["column"] for v in cfg["variables"]]
    miss_counts = {c: int(df[c].isna().sum()) for c in cols}
    miss_mask = df[cols].isna().any(axis=1)
    summary["missing_by_column"] = miss_counts
    summary["rows_removed_missing"] = int(miss_mask.sum())
    summary["missing_rule"] = cfg["missing_rule"]
    df = df[~miss_mask]

    summary["rows_out"] = len(df)
    if len(df) == 0:
        raise PipelineError("No valid rows remain after cleaning.")
    # rename to short keys + a uniform 'group' column
    rename = {v["column"]: v["key"] for v in cfg["variables"]}
    rename[cfg["group_column"]] = "group"
    if cfg.get("order_column") and cfg["order_column"] not in rename:
        pass
    df = df.rename(columns=rename)
    df["group"] = df["group"].astype(str)
    return df.reset_index(drop=True), summary
