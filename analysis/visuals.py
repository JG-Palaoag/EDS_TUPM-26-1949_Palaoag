"""Stage 6: static graphs (PNG) and playable animations (self-contained HTML, Matplotlib).
Heavy-tailed variables are displayed up to cfg['display_percentile']; the number of observations beyond
that limit is stated on the plot, and all statistics use every retained row."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import animation  # noqa: E402
import numpy as np  # noqa: E402

plt.rcParams["animation.embed_limit"] = 60  # MB
COLORS = ["#00a889", "#ff9f1c", "#6c8cff", "#ff5d73", "#b388ff"]


def _lab(cfg, key):
    v = next(v for v in cfg["variables"] if v["key"] == key)
    return v["label"], v["unit"], f"{v['label']} ({v['unit']})"


def _glabel(cfg, g):
    return cfg["group_labels"].get(g, g)


def _sample(df, cfg, seed=42):
    """Reproducible random sample for scatter/animation 1 only (statistics always use every row)."""
    m = cfg.get("plot_max_points")
    return df.sample(m, random_state=seed) if m and len(df) > m else df


def _hi(df, key, cfg):
    p = cfg.get("display_percentile")
    x = df[key].to_numpy(float)
    return float(np.percentile(x, p)) if p else float(x.max())


def _beyond(df, key, cfg):
    return int((df[key] > _hi(df, key, cfg)).sum())


def static_graphs(df, res, cfg, out_dir):
    pk, sk = cfg["primary"], cfg["secondary"]
    _, _, pfull = _lab(cfg, pk)
    _, _, sfull = _lab(cfg, sk)
    figs, n = [], len(df)
    p = cfg.get("display_percentile")
    cut = f"axis shown to the {p}th percentile" if p else ""

    # 1. histogram
    s, hi = res["descriptive"][pk], _hi(df, pk, cfg)
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=110)
    ax.hist(df.loc[df[pk] <= hi, pk], bins=40, range=(float(df[pk].min()), hi), color=COLORS[0],
            edgecolor="white")
    ax.axvline(s["mean"], color="#ff5d73", ls="--", label=f"Mean = {s['mean']:.3g}")
    ax.axvline(s["median"], color="#222", ls=":", label=f"Median = {s['median']:.3g}")
    ax.set(title=f"Distribution of {_lab(cfg, pk)[0]} (n = {n:,}; {cut}; {_beyond(df, pk, cfg):,} windows beyond)",
           xlabel=pfull, ylabel="Number of windows")
    ax.title.set_fontsize(9)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "fig1_histogram.png")
    plt.close(fig)
    figs.append({"file": "fig1_histogram.png", "title": "Histogram", "question":
                 f"How is {_lab(cfg, pk)[0].lower()} distributed and is it symmetric?", "interp": "distribution"})

    # 2. boxplot by group
    groups = [g for g in cfg["groups"] if (df["group"] == g).any()]
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=110)
    data = [df.loc[df["group"] == g, pk] for g in groups]
    bp = ax.boxplot(data, tick_labels=[f"{_glabel(cfg, g)}\n(n={len(d):,})" for g, d in zip(groups, data)],
                    patch_artist=True, showfliers=False)
    for patch, c in zip(bp["boxes"], COLORS):
        patch.set_facecolor(c)
        patch.set_alpha(0.7)
    ax.set(title=f"{_lab(cfg, pk)[0]} by group (IQR whiskers; flagged outliers hidden, counted in tables)",
           ylabel=pfull)
    ax.title.set_fontsize(9)
    fig.tight_layout()
    fig.savefig(out_dir / "fig2_boxplot.png")
    plt.close(fig)
    figs.append({"file": "fig2_boxplot.png", "title": "Boxplot by group", "question":
                 f"Do the comparison groups differ in {_lab(cfg, pk)[0].lower()}?", "interp": "groups"})

    # 3. scatter
    c = res["correlation"].get(f"{pk}|{sk}") or res["correlation"].get(f"{sk}|{pk}")
    r = c["pearson"]["r"] if c else None
    plotted = _sample(df, cfg)
    fig, ax = plt.subplots(figsize=(7, 4.4), dpi=110)
    for i, g in enumerate(groups):
        sub = plotted[plotted["group"] == g]
        ax.scatter(sub[pk], sub[sk], s=6, alpha=0.4, color=COLORS[i % len(COLORS)], label=_glabel(cfg, g),
                   rasterized=True)
    ax.set_xlim(left=0, right=_hi(df, pk, cfg))
    ax.set_ylim(bottom=0, top=_hi(df, sk, cfg))
    rtxt = f"Pearson r = {r:.3f}" if r is not None else "r undefined"
    note = f"; {len(plotted):,} of {n:,} windows plotted" if len(plotted) < n else ""
    ax.set_title(f"{_lab(cfg, sk)[0]} vs {_lab(cfg, pk)[0]}\n({rtxt}, n = {n:,}{note}; {cut})", fontsize=9)
    ax.set(xlabel=pfull, ylabel=sfull)
    ax.legend(markerscale=2)
    fig.tight_layout()
    fig.savefig(out_dir / "fig3_scatter.png")
    plt.close(fig)
    figs.append({"file": "fig3_scatter.png", "title": "Scatter plot", "question":
                 f"Is {_lab(cfg, sk)[0].lower()} associated with {_lab(cfg, pk)[0].lower()}?",
                 "interp": "correlation"})

    # 4. correlation heatmap
    keys = [v["key"] for v in cfg["variables"]]
    mat = np.array([[res["corr_matrix"][a][b] if res["corr_matrix"][a][b] is not None else np.nan
                     for b in keys] for a in keys], float)
    fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=110)
    im = ax.imshow(mat, cmap="coolwarm", vmin=-1, vmax=1)
    labels = [_lab(cfg, k)[0].replace(" (within window)", "").replace(" magnitude", "") for k in keys]
    ax.set_xticks(range(len(keys)), labels, rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(len(keys)), labels, fontsize=8)
    for i in range(len(keys)):
        for j in range(len(keys)):
            ax.text(j, i, "n/a" if np.isnan(mat[i, j]) else f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=9)
    fig.colorbar(im, label="Pearson r")
    ax.set_title("Correlation heatmap")
    fig.tight_layout()
    fig.savefig(out_dir / "fig4_heatmap.png")
    plt.close(fig)
    figs.append({"file": "fig4_heatmap.png", "title": "Correlation heatmap (additional view)", "question":
                 "Which analysis variables move together?", "interp": "correlation"})

    # 5. boxplot per category (e.g. per subject)
    acol = cfg.get("anim_column")
    if acol and acol in df.columns:
        cats = cfg.get("anim_groups") or sorted(df[acol].astype(str).unique())
        cats = [a for a in cats if (df[acol].astype(str) == a).any()]
        fig, ax = plt.subplots(figsize=(9, 4.8), dpi=110)
        ax.boxplot([df.loc[df[acol].astype(str) == a, pk] for a in cats], showfliers=False, patch_artist=True,
                   boxprops={"facecolor": COLORS[2], "alpha": 0.6})
        ax.set_xticks(range(1, len(cats) + 1), [a.split("_")[-1] for a in cats], rotation=90, fontsize=7)
        ax.set(title=f"{_lab(cfg, pk)[0]} by {acol} (all groups pooled; flagged outliers hidden)", ylabel=pfull,
               xlabel=acol)
        ax.title.set_fontsize(9)
        fig.tight_layout()
        fig.savefig(out_dir / "fig5_category_boxplot.png")
        plt.close(fig)
        figs.append({"file": "fig5_category_boxplot.png", "title": f"Boxplot by {acol} (additional view)",
                     "question": f"How much does {_lab(cfg, pk)[0].lower()} vary between {acol} values?",
                     "interp": "groups"})
    return figs


def _save_html(anim, path, fps):
    path.write_text(anim.to_jshtml(fps=fps, default_mode="loop"), encoding="utf-8")


def animation_cumulative(df, cfg, out_dir):
    """Animation 1 - cumulative-observation reveal (axes fixed across frames)."""
    pk, sk = cfg["primary"], cfg["secondary"]
    _, _, pfull = _lab(cfg, pk)
    _, _, sfull = _lab(cfg, sk)
    order_col = cfg.get("order_column")
    d = _sample(df, cfg)
    d = d.sort_values(order_col, kind="stable") if order_col and order_col in df.columns \
        else d.sample(frac=1, random_state=42)          # reproducible random order (no time information)
    groups = [g for g in cfg["groups"] if (d["group"] == g).any()]
    n = len(d)
    frames = max(2, min(cfg["n_animation_frames"], n))
    ks = np.unique(np.linspace(max(1, n // frames), n, frames).astype(int))
    xhi, yhi = _hi(df, pk, cfg), _hi(df, sk, cfg)
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=80)
    ax.set(xlim=(0, xhi), ylim=(0, yhi), xlabel=pfull + " (axis to 99th pct.)", ylabel=sfull)
    cols = {g: ax.scatter([], [], s=8, alpha=0.55, color=COLORS[i % len(COLORS)], label=_glabel(cfg, g))
            for i, g in enumerate(groups)}
    ax.legend(loc="upper right", markerscale=2)
    title = ax.set_title("", fontsize=9)
    arrs = {g: d.loc[d["group"] == g, [pk, sk]].to_numpy() for g in groups}
    pos = {g: np.where(d["group"].to_numpy() == g)[0] for g in groups}
    fig.tight_layout()

    def update(i):
        k = ks[i]
        for g in groups:
            cols[g].set_offsets(arrs[g][pos[g] < k])
        title.set_text(f"Frame {i + 1}/{len(ks)}: first {k:,} of {n:,} plotted windows ({cfg['order_label']})")
        return list(cols.values()) + [title]

    anim = animation.FuncAnimation(fig, update, frames=len(ks), interval=350, blit=False)
    path = out_dir / "anim1_cumulative_reveal.html"
    _save_html(anim, path, fps=3)
    plt.close(fig)
    return {"file": path.name, "title": "Animation 1 - Cumulative window reveal",
            "frame_variable": f"Cumulative number of windows revealed, in {cfg['order_label']}",
            "description": (f"Each frame adds more windows to the {_lab(cfg, sk)[0]}-vs-{_lab(cfg, pk)[0]} scatter. "
                            f"Axes are fixed so growth of the point cloud is comparable. The file contains no "
                            f"timestamps, so frames show accumulated observations, not elapsed time.")}


def animation_groups(df, cfg, out_dir):
    """Animation 2 - distribution of the primary variable per category (e.g. subject), groups overlaid."""
    pk = cfg["primary"]
    _, unit, pfull = _lab(cfg, pk)
    lbl = _lab(cfg, pk)[0]
    gcol = cfg.get("anim_column") or "group"
    cats = cfg.get("anim_groups") or sorted(df[gcol].astype(str).unique())
    cats = [c for c in cats if (df[gcol].astype(str) == c).any()]
    series = [g for g in cfg["groups"] if (df["group"] == g).any()] if cfg.get("anim_overlay_groups") else [None]
    hi = _hi(df, pk, cfg)
    edges = np.histogram_bin_edges(df[pk], bins=30, range=(float(df[pk].min()), hi))
    centers, width = (edges[:-1] + edges[1:]) / 2, np.diff(edges) * 0.95

    def frame_data(mask, g):
        m = mask if g is None else mask & (df["group"] == g).to_numpy()
        x = df.loc[m, pk].to_numpy()
        pct = 100 * np.histogram(x, bins=edges)[0] / x.size if x.size else np.zeros(len(centers))
        return x, pct

    allmask = np.ones(len(df), bool)
    frames = [("All observations", allmask)] + [(c.split("_")[-1] if gcol == "subject_id" else c.replace("_", " "),
                                                  (df[gcol].astype(str) == c).to_numpy()) for c in cats]
    data = [[frame_data(m, g) for g in series] for _, m in frames]
    ymax = max(p.max() for row in data for _, p in row) * 1.15
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=80)
    ax.set(xlim=(edges[0], edges[-1]), ylim=(0, ymax), xlabel=pfull + " (axis to 99th pct.)",
           ylabel="Percent of the series' windows per bin")
    bars = [ax.bar(centers, np.zeros(len(centers)), width=width, alpha=0.6, color=COLORS[i % len(COLORS)],
                   label=_glabel(cfg, g) if g else lbl) for i, g in enumerate(series)]
    ax.legend(loc="upper right", fontsize=8)
    title = ax.set_title("", fontsize=9)
    fig.tight_layout()

    def update(i):
        name = frames[i][0]
        parts = []
        for bs, (x, pct), g in zip(bars, data[i], series):
            for b, h in zip(bs, pct):
                b.set_height(h)
            parts.append(f"{(_glabel(cfg, g) if g else 'all')}: n={x.size:,}" + (f", mean={x.mean():.3g}" if x.size else ""))
        title.set_text(f"{gcol}: {name} | " + " | ".join(parts) + f" ({unit})")
        return [b for bs in bars for b in bs] + [title]

    anim = animation.FuncAnimation(fig, update, frames=len(frames), interval=1200, blit=False)
    path = out_dir / "anim2_distribution_by_category.html"
    _save_html(anim, path, fps=1)
    plt.close(fig)
    return {"file": path.name, "title": f"Animation 2 - Distribution by {gcol}",
            "frame_variable": f"Category label ({gcol}); first frame = all retained observations",
            "description": (f"Each frame shows the {lbl} distribution for one {gcol}, with the comparison groups "
                            f"overlaid as percentages of their own windows (so unequal group sizes stay comparable). "
                            f"Horizontal and vertical scales are identical in every frame and the horizontal axis is "
                            f"truncated at the {cfg.get('display_percentile', 100)}th percentile of the retained data.")}
