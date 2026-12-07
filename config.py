"""Project configuration.

EDIT THE `TOPIC` DICTIONARY to match YOUR approved Topic ID, dataset and unique filter.
Everything in the pipeline (filtering, statistics, plots, animations, dashboard text)
reads from this one place, so no statistic is hard-coded anywhere else.

The defaults below are pre-configured for BIO-04 (Gait Dynamics and Fall Detection).
Replace the dataset details, column names and filter with your approved ones.
"""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# SisFall sensor scaling (raw ADC counts -> physical units), from the SisFall documentation:
#   acceleration [g]   = (2*16 / 2**13)   * counts   (ADXL345, +-16 g, 13 bit)
#   angular rate [deg/s] = (2*2000 / 2**16) * counts (ITG3200, +-2000 deg/s, 16 bit)
# Sanity check on this file: median window-mean |a| = 258 counts -> 1.01 g at rest. Verify against the source documentation.
ACC_SCALE = 2 * 16 / 2 ** 13
GYRO_SCALE = 2 * 2000 / 2 ** 16

TOPIC = {
    # ---- identity -----------------------------------------------------------------
    "topic_id": "BIO-04",
    "pillar": "Biomedical and Wearable Systems",
    "title": "Gait Dynamics and Fall Detection: Window-Level Accelerometer and Gyroscope Features in the SisFall Data",
    "problem": (
        "Falls are a major health risk, and wearable motion sensors are widely proposed for monitoring them. "
        "This application compares window-level accelerometer and gyroscope features between windows labelled "
        "NORMAL (daily activities) and FALL. It describes observed differences in the dataset; it does not "
        "claim fall detection, which would need evaluation against ground-truth impact labels."
    ),
    "purpose": (
        "A protected dashboard that reproducibly loads, filters, cleans and analyses the approved feature "
        "dataset and presents statistics, static graphs and two playable data animations."
    ),
    # ---- dataset --------------------------------------------------------------------
    "dataset_name": "combined_features.csv (windowed motion features), SisFall subset",
    "dataset_url": "https://www.kaggle.com/datasets/darshantiwari17/fall-detection/data",
    "dataset_provider": "Compiled feature file from SisFall, UCI HAR and UCI Postural data; SisFall by SISTEMIC, Universidad de Antioquia",
    "dataset_license": "CC BY 4.0",
    "dataset_file": os.environ.get("EDS_DATASET_PATH", "data/raw/combined_features.csv.gz"),
    "disclosure": (
        "Each row is one time WINDOW summarised by mean/std/min/max features, not a raw signal, and the file has no "
        "timestamp or sampling-interval column. Only the SisFall rows are analysed because the other sources use different "
        "units and have no FALL label. SisFall falls are simulated by volunteers in a laboratory. The label appears "
        "to be assigned per trial, so FALL windows include quiet periods before and after the impact; group "
        "differences therefore describe labelled trials, not impact moments. Windows from the same subject are not "
        "independent. Window length and overlap must be confirmed from the file's source documentation."
    ),
    "required_columns": ["acc_mag_max", "acc_mag_min", "acc_mag_std", "gyro_mag_std",
                         "label", "subject_id", "dataset"],
    "numeric_columns": ["acc_mag_max", "acc_mag_min", "acc_mag_std", "gyro_mag_std"],
    # derived in stage 2 (raw counts, before scaling): range = max - min of |a| within the window
    "derived": [{"column": "acc_mag_range", "from": ["acc_mag_max", "acc_mag_min"], "method": "difference"}],
    # ---- analysis variables (need >= 2). 'scale' converts raw counts to the stated unit in stage 2 ----------
    "variables": [
        {"column": "acc_mag_max", "key": "acc_mag_max", "label": "Peak acceleration magnitude", "unit": "g", "scale": ACC_SCALE},
        {"column": "acc_mag_std", "key": "acc_mag_std", "label": "Acceleration magnitude std (within window)", "unit": "g", "scale": ACC_SCALE},
        {"column": "acc_mag_range", "key": "acc_mag_range", "label": "Acceleration magnitude range (within window)", "unit": "g", "scale": ACC_SCALE},
        {"column": "gyro_mag_std", "key": "gyro_mag_std", "label": "Angular-rate magnitude std (within window)", "unit": "deg/s", "scale": GYRO_SCALE},
    ],
    "primary": "acc_mag_std",     # histogram / boxplot variable, x-axis of scatter
    "secondary": "gyro_mag_std",  # y-axis of scatter
    "date_column": None,
    "elapsed_column": None,       # no timestamp in this file -> animation 1 uses cumulative observations
    "order_column": None,
    "order_label": "cumulative windows (random order, NOT time)",
    "display_percentile": 99,     # plots show up to this percentile (heavy right tails); counts beyond are stated
    # animation 2: one frame per subject, both groups overlaid, fixed scales
    "anim_column": "subject_id",
    "anim_groups": None,          # None = all subjects present, sorted
    "anim_overlay_groups": True,
    # ---- unique filter (APPLIED IN PYTHON, stage 3, after standardisation, before cleaning) ----------
    # ops: in | eq | between | gte | lte.  Students sharing BIO-04 need different instructor-approved subsets.
    "filters": [
        {"column": "dataset", "op": "eq", "value": "SisFall",
         "note": "Only the SisFall source has FALL labels and one consistent unit system"},
        {"column": "label", "op": "in", "value": ["NORMAL", "FALL"],
         "note": "The two comparison classes"},
        # ADD YOUR DISTINGUISHING CONDITION, e.g. a subject subset approved by the instructor:
        # {"column": "subject_id", "op": "in",
        #  "value": ["SISFALL_SA01", "SISFALL_SA02", "SISFALL_SA03", "SISFALL_SA04", "SISFALL_SA05", "SISFALL_SA06"],
        #  "note": "Subjects approved for this analysis"},
    ],
    # ---- comparison groups -----------------------------------------------------------
    "group_column": "label",
    "groups": ["NORMAL", "FALL"],
    "group_labels": {"NORMAL": "NORMAL windows", "FALL": "FALL windows"},
    # ---- cleaning rules -------------------------------------------------------------
    "duplicate_subset": None,     # None = whole-row duplicates
    "valid_ranges": {             # applied AFTER scaling, in physical units
        "acc_mag_max": (0, 27.72),    # ADXL345 +-16 g per axis -> max magnitude 16*sqrt(3) = 27.7 g
        "acc_mag_std": (0, None), "acc_mag_range": (0, None), "gyro_mag_std": (0, None),
    },
    "missing_rule": (
        "Listwise deletion on the analysis variables: a row is removed only if one of the analysis "
        "variables is missing, so no value is imputed or replaced by zero."
    ),
    "outlier_k": 1.5,
    "ddof": 1,
    "n_animation_frames": 24,
    "plot_max_points": 20000,     # scatter plots show a reproducible random sample; statistics use all rows
}

# ---- paths ----------------------------------------------------------------------------
DATA_FILE = BASE_DIR / TOPIC["dataset_file"]
CLEANED_FILE = BASE_DIR / "data" / "processed" / "cleaned_data.csv"
OUT_STATIC = BASE_DIR / "outputs" / "static"
OUT_ANIM = BASE_DIR / "outputs" / "animations"
OUT_TABLES = BASE_DIR / "outputs" / "tables"
RESULTS_FILE = OUT_TABLES / "results.json"
INSTANCE_DIR = BASE_DIR / "instance"


def get_secret_key() -> str:
    """Secret key comes from the environment/.env, else a generated git-ignored file."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    INSTANCE_DIR.mkdir(exist_ok=True)
    key_file = INSTANCE_DIR / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()
