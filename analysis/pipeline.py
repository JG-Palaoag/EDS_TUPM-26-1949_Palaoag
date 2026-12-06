"""Orchestrates the 8 stages. Kept separate from Flask routes and authentication."""
import json
import time
from datetime import datetime

import numpy as np
import pandas as pd

import config
from .cleaning import apply_filters, clean_data
from .errors import PipelineError
from .loader import load_dataset, standardize
from .stats import analyze
from .visuals import animation_cumulative, animation_groups, static_graphs


def _write_tables(res, summary, cfg):
    rows = []
    for key, s in res["descriptive"].items():
        rows.append({"variable": key, **s})
    pd.DataFrame(rows).to_csv(config.OUT_TABLES / "descriptive_statistics.csv", index=False)
    g_rows = []
    for g, info in res["groups"].items():
        for key, s in info["stats"].items():
            g_rows.append({"group": g, "variable": key, "group_n": info["n"], **s})
    pd.DataFrame(g_rows).to_csv(config.OUT_TABLES / "group_comparison.csv", index=False)
    with open(config.OUT_TABLES / "cleaning_summary.json", "w") as fh:
        json.dump(summary, fh, indent=2)


def run_pipeline(cfg=None):
    """Run load -> standardize -> filter -> clean -> analyze -> visualize -> export."""
    cfg = cfg or config.TOPIC
    if len(cfg["variables"]) < 2:
        raise PipelineError("At least two numerical variables are required.")
    t0 = time.perf_counter()
    stages = []

    def mark(name, df):
        stages.append({"stage": name, "rows": int(len(df)), "seconds": round(time.perf_counter() - t0, 3)})

    for d in (config.OUT_STATIC, config.OUT_ANIM, config.OUT_TABLES, config.CLEANED_FILE.parent):
        d.mkdir(parents=True, exist_ok=True)

    raw = load_dataset(config.BASE_DIR / cfg["dataset_file"], cfg["required_columns"])
    mark("1 Load", raw)
    std, conv_fail = standardize(raw, cfg)
    mark("2 Standardize", std)
    filt, filter_steps = apply_filters(std, cfg["filters"])
    mark("3 Filter", filt)
    clean, summary = clean_data(filt, cfg)
    summary.update({"rows_loaded": int(len(raw)), "conversion_failures": conv_fail,
                    "unit_conversions": [f"{v['column']} x {v['scale']:.8g} -> {v['unit']}"
                                         for v in cfg["variables"] if v.get("scale") not in (None, 1)],
                    "rows_after_filter": int(len(filt))})
    mark("4 Clean", clean)

    res = analyze(clean, cfg)
    mark("5 Analyze", clean)

    figs = static_graphs(clean, res, cfg, config.OUT_STATIC)
    anims = [animation_cumulative(clean, cfg, config.OUT_ANIM), animation_groups(clean, cfg, config.OUT_ANIM)]
    mark("6 Visualize", clean)

    clean.to_csv(config.CLEANED_FILE, index=False)
    _write_tables(res, summary, cfg)
    mark("8 Export", clean)  # stage 7 (Present) is performed by the Flask views

    out = {
        "meta": {
            "topic_id": cfg["topic_id"], "title": cfg["title"], "dataset": cfg["dataset_name"],
            "dataset_url": cfg["dataset_url"], "n_analyzed": int(len(clean)),
            "subset": "; ".join(f"{f['column']} {f['op']} {f['value']}" for f in cfg["filters"]),
            "generated": datetime.now().isoformat(timespec="seconds"),
            "runtime_seconds": round(time.perf_counter() - t0, 3),
            "runtime_scope": "Load through export (excludes web rendering); single run on the local machine.",
            "rows_loaded": int(len(raw)), "numpy": np.__version__, "pandas": pd.__version__,
            "ddof": cfg["ddof"],
        },
        "filter_steps": filter_steps, "cleaning": summary, "stages": stages,
        "stats": res, "figures": figs, "animations": anims,
    }
    with open(config.RESULTS_FILE, "w") as fh:
        json.dump(out, fh, indent=2)
    return out


def load_results():
    """Return cached results (identified by meta.generated/subset) or None."""
    if not config.RESULTS_FILE.exists():
        return None
    try:
        with open(config.RESULTS_FILE) as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError):
        return None
