"""Optional stand-alone pipeline runner:  python main.py"""
from analysis import run_pipeline, PipelineError

if __name__ == "__main__":
    try:
        r = run_pipeline()
        print(f"OK: {r['meta']['n_analyzed']} rows analysed in {r['meta']['runtime_seconds']} s")
        for s in r["stages"]:
            print(f"  {s['stage']:<16} rows={s['rows']:<7} t={s['seconds']}s")
    except PipelineError as exc:
        raise SystemExit(f"Pipeline error: {exc}")
