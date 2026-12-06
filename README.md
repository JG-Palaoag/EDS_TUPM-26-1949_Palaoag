# Engineering Data Analytics Web Application

**Topic ID:** BIO-04 (Biomedical and Wearable Systems, Gait Dynamics and Fall Detection)
**Title:** Gait Dynamics and Fall Detection: Window-Level Accelerometer and Gyroscope Features in the SisFall Data
**Student:** Palaoag (student no. 9) · **Course:** Computer Programming 1 · TUP Manila · AY 2026-2027

> Edit **`config.py`** (the `TOPIC` dictionary): source URL, license and your approved
> **unique filter**. Nothing is hard-coded: all statistics and charts are computed from the data by `analysis/`.

## Dataset: combined_features.csv (SisFall subset)
- File: `combined_features.csv` (209,526 rows × 35 columns) = **window-level summary features**
  (mean/std/min/max of each acceleration and angular-rate axis and magnitude) plus `label`, `subject_id`, `dataset`.
- It mixes three sources (SisFall, UCI HAR, UCI Postural) with **different units**. Only **SisFall** has `FALL` labels,
  so the unique filter keeps `dataset == "SisFall"` (181,774 windows, 23 subjects; labels NORMAL 104,240 / FALL 77,534).
- Units: SisFall values are raw sensor counts. Stage 2 converts them: acceleration g = counts × 32/2¹³, angular rate
  deg/s = counts × 4000/2¹⁶ (SisFall documentation; check: median resting |a| = 1.01 g). Conversions appear on the Data page.
- Analysis variables: peak |a| (g), std of |a| (g), range of |a| (= max − min, derived), std of |ω| (deg/s).
- Comparison groups: NORMAL vs FALL windows.
- Source URL, license and citation: **fill in `config.py`** (compiled file AND original SisFall paper, Sucerquia et al., Sensors 2017).
- **Limitations:** no timestamp or sampling interval, so animation 1 uses cumulative windows (random order) and animation 2 uses
  subject frames, both labelled as non-time; window length/overlap unknown (confirm from the file's source); the FALL label seems
  trial-level (includes quiet periods around the impact); windows of one subject are not independent; falls are simulated.
- Scope: pattern comparison only. A fall-*detection* claim needs evaluation against ground-truth impact labels.

### Using the file
Put `combined_features.csv` at `data/raw/combined_features.csv` (the default). To get a smaller, GitHub-friendly copy:
```bash
python tools/prepare_subset.py --input path/to/combined_features.csv --output data/raw/sisfall_features.csv
# then set EDS_DATASET_PATH=data/raw/sisfall_features.csv in .env (or dataset_file in config.py)
```
GitHub rejects single files > 100 MB. If the license forbids redistribution, do not commit the data; document these steps.

## Retained from Laboratory Activity 10 / new features
Retained: Flask structure, `models.py` (User), `forms.py`, Flask-WTF validation + CSRF, Flask-SQLAlchemy (SQLite),
Flask-Login, `base.html` navigation, protected-page pattern.
New: animated Sign In / Sign Up / Sign Out, research dashboard, dataset & cleaning view, methodology page,
`analysis/` pipeline (load → standardize → filter → clean → analyze → visualize → export), 5 static graphs,
2 playable animations (cumulative reveal, per-subject distributions), protected output downloads, error handling.

## Setup
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```
**Secret key:** copy `.env.example` to `.env` and set `SECRET_KEY`. If omitted, a random key is generated once into
`instance/secret.key` (git-ignored). Never commit either file.

**Database:** an empty SQLite account database (`instance/app.db`) is created automatically on first launch
(or run `flask --app app init-db`). No accounts are shipped.

## Run
```bash
python app.py          # then open http://127.0.0.1:5000
```
1. **Sign up** (`/register`): valid email, password ≥ 8 chars with a letter and a number, matching confirmation.
2. **Sign in** (`/login`) → redirected to the protected dashboard.
3. **Regenerate analysis:** press **Run analysis / Refresh results** on the dashboard
   (or `python main.py` from the command line). Outputs are written to `outputs/` and `data/processed/`.
4. **Visualizations:** 4 static graphs (PNG) and 2 animations appear in the dashboard. Use the ▶ / ❚❚ controls under each
   animation to play and pause. Exported copies: `outputs/static/*.png`, `outputs/animations/*.html` (self-contained).
5. **Sign out** uses a POST button (CSRF protected) and shows an animated confirmation with a link back to Sign In.

## Project layout
```
app.py  models.py  forms.py  extensions.py  config.py  main.py
tools/      prepare_subset.py  (optional SisFall-only copy of the features file)
analysis/   loader.py  cleaning.py  stats.py  visuals.py  pipeline.py  errors.py
templates/  static/ (public CSS/JS only)  data/raw  data/processed
outputs/static  outputs/animations  outputs/tables   (served only through login-protected routes)
tests/      smoke_test.py  make_smoke_data.py
```

## Testing
`python tests/smoke_test.py` runs register → login → protected access → analysis → logout against a temporary database.
For an offline code check without the real dataset: `python tests/make_smoke_data.py` then
`EDS_DATASET_PATH=tests/smoke_features.csv python tests/smoke_test.py`. That file is SYNTHETIC test input only;
**never** report results from it.

## Error handling demo
Rename the dataset file and press *Run analysis* → readable "Dataset file not found" message. Other handled cases:
missing columns, conversion failures, empty filter result, insufficient data, invalid login, duplicate registration,
expired CSRF/session.

## Known limitations
Associations are not causation; IQR outliers are statistical flags, not faults; see the dataset limitations above; timing is for the pipeline on one machine.
