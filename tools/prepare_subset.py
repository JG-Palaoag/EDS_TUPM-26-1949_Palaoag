"""Optional: write a SisFall-only copy of combined_features.csv (smaller, easier to commit to GitHub).

    python tools/prepare_subset.py --input path/to/combined_features.csv --output data/raw/sisfall_features.csv

Then set dataset_file in config.py (or EDS_DATASET_PATH in .env) to that output. The original file is only read.
Also prints the sources, labels and subjects so you can choose your unique filter.
GitHub rejects single files over 100 MB, so do not commit a larger file."""
import argparse
from pathlib import Path

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
ap.add_argument("--output", default="data/raw/sisfall_features.csv")
ap.add_argument("--source", default="SisFall")
a = ap.parse_args()
if not Path(a.input).is_file():
    raise SystemExit(f"Input file not found: {a.input}")
df = pd.read_csv(a.input)
need = {"dataset", "label", "subject_id"}
if not need <= set(df.columns):
    raise SystemExit(f"Missing columns: {sorted(need - set(df.columns))}")
print("Rows per source dataset:\n", df.dataset.value_counts().to_string())
sub = df[df.dataset == a.source]
if sub.empty:
    raise SystemExit(f"No rows with dataset == '{a.source}'.")
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
sub.to_csv(a.output, index=False)
print(f"\nWrote {a.output}: {len(sub):,} rows ({Path(a.output).stat().st_size / 1e6:.1f} MB)")
print("Labels:\n", sub.label.value_counts().to_string())
print(f"\n{sub.subject_id.nunique()} subjects:", ", ".join(sorted(sub.subject_id.unique())))
print("Windows per subject (min/max):", sub.groupby("subject_id").size().min(), "/", sub.groupby("subject_id").size().max())
