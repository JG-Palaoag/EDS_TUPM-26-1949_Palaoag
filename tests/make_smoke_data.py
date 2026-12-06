"""Creates a SYNTHETIC file with the combined_features.csv schema, ONLY for offline code testing.
NEVER submit results from it. Use your real dataset."""
import numpy as np
import pandas as pd

rng = np.random.default_rng(0)
rows = []
for src, subs, labs, scale in [("SisFall", [f"SISFALL_SA{i:02d}" for i in range(1, 9)], ["NORMAL", "FALL"], 256),
                               ("UCI_HAR", [f"UCI_HAR_{i}" for i in range(1, 4)], ["NORMAL", "LYING"], 1),
                               ("UCI_POSTURAL", [f"UCI_POSTURAL_USER_{i:02d}" for i in range(1, 4)], ["NORMAL"], 1)]:
    n = 3000 if src == "SisFall" else 300
    sd = rng.exponential(0.2, n) * scale
    d = pd.DataFrame({
        "acc_mag_std": sd, "acc_mag_min": scale * (1 - rng.uniform(0, .4, n)),
        "acc_mag_max": scale * (1 + rng.uniform(0, .5, n)) + 3 * sd,
        "gyro_mag_std": sd * 2.2 + rng.normal(0, 1, n).clip(0),
        "label": rng.choice(labs, n), "subject_id": rng.choice(subs, n), "dataset": src})
    rows.append(d)
df = pd.concat(rows).sample(frac=1, random_state=1).reset_index(drop=True)
df.loc[3, "acc_mag_std"] = np.nan
df.to_csv("tests/smoke_features.csv", index=False)
print("wrote tests/smoke_features.csv", df.shape)
