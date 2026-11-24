"""
================================================================================
test.py  -  repeated runs: several models x several runs each

For every model in MODELS_TO_TEST, runs generation and validation
NUM_RUNS_PER_MODEL times with the settings in config.py, each run in its own
folder: outputs/generator/Experiment_Results/<model>/Run_<n>/. Runs that
already have results are skipped, so an interrupted experiment can resume.

    python semrbac/generator/test.py
    python semrbac/generator/analyse_test_results.py     mean and spread per model
================================================================================
"""

import os

import pandas as pd

from config import OUTPUT_DIR, config
from main import load_sbert, run_generation, run_validation
from utils_data import load_role_map

MODELS_TO_TEST = ["gemma3:12b", "llama3.1:8b", "llama3:latest", "mistral:7b", "gpt-5", "deepseek-r1:8b",
                  "gemini-2.5-flash"]
NUM_RUNS_PER_MODEL = 5
BASE_RESULTS_DIR = os.path.join(OUTPUT_DIR, "Experiment_Results")
METRICS = ["avg_alignment_score", "avg_precision", "avg_recall"]


def run_experiment():
    sbert_model = load_sbert(config)
    rows = []

    for model in MODELS_TO_TEST:
        for run in range(1, NUM_RUNS_PER_MODEL + 1):
            run_dir = os.path.join(BASE_RESULTS_DIR, model.replace(":", "_"), f"Run_{run}")
            results_file = os.path.join(run_dir, "validation_results.json")
            print(f"\n=== {model} | run {run}/{NUM_RUNS_PER_MODEL} -> {run_dir}")
            if not os.path.exists(results_file):
                config.OUTPUT_DIR = run_dir
                config.LLM_MODEL_NAME = model
                config.RANDOM_SEED = run                # different example roles in each run
                config.VALIDATION_RESULTS_JSON = results_file
                try:
                    run_generation(config, sbert_model)
                    run_validation(config, sbert_model, with_report=False)
                except Exception as e:
                    print(f"!! Run failed: {e}")
                    continue
            if os.path.exists(results_file):
                rows.append({"Model": model, "Run": run, **load_role_map(results_file)["summary_metrics"]})

    if rows:
        df = pd.DataFrame(rows)
        df.to_csv(os.path.join(BASE_RESULTS_DIR, "all_runs_raw.csv"), index=False)
        summary = df.groupby("Model")[METRICS].agg(["mean", "std"])
        summary.to_csv(os.path.join(BASE_RESULTS_DIR, "final_model_comparison.csv"))
        print(summary)


if __name__ == "__main__":
    run_experiment()
