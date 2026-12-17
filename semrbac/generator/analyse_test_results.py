"""
================================================================================
analyse_test_results.py  -  mean and spread per model over the runs of test.py

Reads outputs/generator/Experiment_Results/<model>/Run_<n>/validation_results.json
and writes
Experiment_Results/detailed_raw_metrics.csv and Final_Advanced_Comparison.csv.
================================================================================
"""

import glob
import json
import os

import pandas as pd

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "generator",
                           "Experiment_Results")
COLUMNS = {
    ("summary_metrics", "avg_precision"): "Precision",
    ("summary_metrics", "avg_recall"): "Recall",
    ("summary_metrics", "avg_f1"): "F1",
}


def analyse():
    files = glob.glob(os.path.join(RESULTS_DIR, "*", "*", "validation_results.json"))
    if not files:
        print(f"No results in {RESULTS_DIR}. Run test.py first.")
        return
    rows = []
    for path in files:
        parts = os.path.normpath(path).split(os.sep)
        model, run = parts[-3], parts[-2]
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        rows.append({"Model": model, "Run": run,
                     **{name: data.get(section, {}).get(key) for (section, key), name in COLUMNS.items()}})

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RESULTS_DIR, "detailed_raw_metrics.csv"), index=False)
    grouped = df.groupby("Model")[list(COLUMNS.values())].agg(["mean", "std"]).round(4)
    grouped.to_csv(os.path.join(RESULTS_DIR, "Final_Advanced_Comparison.csv"))
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    print(grouped)


if __name__ == "__main__":
    analyse()
