"""Stage 5: statistics using NumPy. Sample statistics are used (ddof=1 by default)."""
import itertools

import numpy as np
import pandas as pd

from .errors import InsufficientDataError


def _f(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if (np.isnan(v) or np.isinf(v)) else v


def skewness(x):
    """Population moment skewness g1 = m3 / m2^1.5 (Fisher-Pearson, no bias correction)."""
    x = np.asarray(x, float)
    m = x.mean()
    m2 = np.mean((x - m) ** 2)
    if m2 == 0:
        return None
    return _f(np.mean((x - m) ** 3) / m2 ** 1.5)


def iqr_mask(x, k=1.5):
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    return (x < q1 - k * iqr) | (x > q3 + k * iqr)


def describe(x, ddof=1, k=1.5):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = int(x.size)
    if n < max(4, ddof + 2):
        raise InsufficientDataError(f"Only {n} observations: not enough for descriptive statistics.")
    q1, q3 = np.percentile(x, [25, 75])
    mask = iqr_mask(x, k)
    mean, median = np.mean(x), np.median(x)
    return {
        "count": n, "mean": _f(mean), "median": _f(median),
        "std": _f(np.std(x, ddof=ddof)), "variance": _f(np.var(x, ddof=ddof)),
        "min": _f(x.min()), "max": _f(x.max()), "range": _f(np.ptp(x)),
        "q1": _f(q1), "q3": _f(q3), "iqr": _f(q3 - q1),
        "mean_minus_median": _f(mean - median),
        "skewness": skewness(x),
        "outliers_iqr": int(mask.sum()),
        "outlier_pct": _f(100 * mask.mean()),
        "lower_fence": _f(q1 - k * (q3 - q1)), "upper_fence": _f(q3 + k * (q3 - q1)),
    }


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if x.size < 3:
        return {"r": None, "n": int(x.size), "note": "Fewer than 3 paired observations."}
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return {"r": None, "n": int(x.size), "note": "A variable is constant; correlation is undefined."}
    return {"r": _f(np.corrcoef(x, y)[0, 1]), "n": int(x.size), "note": ""}


def spearman(x, y):
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    return pearson(rx, ry)


def strength(r):
    if r is None:
        return "undefined"
    a = abs(r)
    word = "negligible" if a < 0.1 else "weak" if a < 0.3 else "moderate" if a < 0.5 else "strong" if a < 0.8 else "very strong"
    return f"{word} {'positive' if r > 0 else 'negative' if r < 0 else ''}".strip()


def analyze(df, cfg):
    ddof, k = cfg["ddof"], cfg["outlier_k"]
    keys = [v["key"] for v in cfg["variables"]]
    meta = {v["key"]: v for v in cfg["variables"]}
    res = {"descriptive": {}, "groups": {}, "correlation": {}, "corr_matrix": {}}
    for key in keys:
        res["descriptive"][key] = describe(df[key], ddof, k)
    for g in cfg["groups"]:
        sub = df[df["group"] == g]
        res["groups"][g] = {"n": int(len(sub)), "stats": {}}
        for key in keys:
            try:
                res["groups"][g]["stats"][key] = describe(sub[key], ddof, k)
            except InsufficientDataError as exc:
                res["groups"][g]["stats"][key] = {"error": str(exc), "count": int(len(sub))}
    for a, b in itertools.combinations(keys, 2):
        res["correlation"][f"{a}|{b}"] = {
            "pearson": pearson(df[a], df[b]), "spearman": spearman(df[a], df[b]),
            "labels": [meta[a]["label"], meta[b]["label"]],
        }
    res["corr_matrix"] = {a: {b: (1.0 if a == b else pearson(df[a], df[b])["r"]) for b in keys} for a in keys}
    res["meta"] = {"ddof": ddof, "outlier_k": k}
    res["interpretations"] = interpret(res, cfg)
    return res


def _u(cfg, key):
    return next(v for v in cfg["variables"] if v["key"] == key)


def interpret(res, cfg):
    """Auto-generated interpretations built from the computed numbers (nothing hard-coded)."""
    ddof_txt = "sample" if cfg["ddof"] == 1 else "population"
    out = {}
    d = res["descriptive"]
    parts = []
    for key, s in d.items():
        v = _u(cfg, key)
        direction = "above" if s["mean_minus_median"] > 0 else "below" if s["mean_minus_median"] < 0 else "equal to"
        parts.append(
            f"{v['label']}: mean {s['mean']:.2f} {v['unit']}, median {s['median']:.2f} {v['unit']} "
            f"(mean is {direction} the median by {abs(s['mean_minus_median']):.2f}); "
            f"{ddof_txt} std {s['std']:.2f} {v['unit']}, variance {s['variance']:.2f} {v['unit']}²."
        )
    out["descriptive"] = " ".join(parts)

    parts = []
    for key, s in d.items():
        v = _u(cfg, key)
        sk = s["skewness"]
        if sk is None:
            parts.append(f"{v['label']}: skewness undefined (no spread).")
            continue
        shape = "approximately symmetric" if abs(sk) < 0.5 else ("right-skewed" if sk > 0 else "left-skewed")
        parts.append(f"{v['label']}: skewness {sk:.2f} ({shape}), range {s['range']:.2f} {v['unit']}, "
                     f"IQR {s['iqr']:.2f} {v['unit']}.")
    out["distribution"] = " ".join(parts)

    parts = []
    for key, s in d.items():
        v = _u(cfg, key)
        parts.append(f"{v['label']}: {s['outliers_iqr']} observations ({s['outlier_pct']:.2f}%) fall outside "
                     f"[{s['lower_fence']:.2f}, {s['upper_fence']:.2f}] {v['unit']} (IQR rule, k={cfg['outlier_k']}).")
    out["outliers"] = (" ".join(parts) + " These are statistical flags only: they may reflect operating "
                       "events, measurement issues or valid variation and are not treated as faults. "
                       "No flagged observation was removed.")

    parts = []
    for pair, c in res["correlation"].items():
        p, s = c["pearson"], c["spearman"]
        if p["r"] is None:
            parts.append(f"{c['labels'][0]} vs {c['labels'][1]}: {p['note']}")
        else:
            sp = f", Spearman rho = {s['r']:.3f}" if s["r"] is not None else ""
            parts.append(f"{c['labels'][0]} vs {c['labels'][1]}: Pearson r = {p['r']:.3f} "
                         f"({strength(p['r'])}){sp}, n = {p['n']}.")
    out["correlation"] = (" ".join(parts) + " Pearson measures linear association only; association does "
                          "not establish causation.")

    pk = cfg["primary"]
    pv = _u(cfg, pk)
    parts = []
    for g, info in res["groups"].items():
        s = info["stats"][pk]
        lab = cfg["group_labels"].get(g, g)
        if "error" in s:
            parts.append(f"{lab}: n = {info['n']} (insufficient for statistics).")
        else:
            parts.append(f"{lab}: n = {info['n']}, mean {s['mean']:.2f}, median {s['median']:.2f}, "
                         f"std {s['std']:.2f} {pv['unit']}.")
    out["groups"] = (f"{pv['label']} by group. " + " ".join(parts) +
                     " Differences describe this observed sample only; unequal group sizes should be considered.")
    return out
