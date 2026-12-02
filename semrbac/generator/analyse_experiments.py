"""
================================================================================
analyse_experiments.py  (formerly analyse_test_results.py)

This script analyzes the output of the multi-model experiment runner.
It:
1. Crawls the 'Experiment_Results' directory.
2. Loads every 'validation_results.json' file found.
3. Extracts both standard metrics (Precision/Recall) and advanced metrics (JSD/Jaccard).
4. Aggregates the data by Model.
5. Generates a final comparison CSV with Mean and Standard Deviation.
================================================================================
"""

import argparse
import os
import json
import pandas as pd
import glob
import numpy as np

# Configuration (paths resolved relative to the repository, see config.py)
from config import OUTPUT_DIR
# Set in __main__ from --config-name (default: the "experiments" config folder).
RESULTS_DIR = os.path.join(OUTPUT_DIR, "experiments", "Experiment_Results")
OUTPUT_FILE = "Final_Advanced_Comparison.csv"


def analyze():
    print(f"--- Analyzing results in '{RESULTS_DIR}' ---")

    # 1. Find all result files recursively
    # Pattern: Experiment_Results/<Model>/Run_<X>/validation_results.json
    search_pattern = os.path.join(RESULTS_DIR, "*", "*", "validation_results.json")
    files = glob.glob(search_pattern)

    if not files:
        print("No result files found. Have you run 'run_experiments.py' yet?")
        return

    print(f"Found {len(files)} run files. Processing...")

    all_data = []

    # 2. Extract metrics from each file
    for filepath in files:
        try:
            # Extract Model Name and Run ID from path
            # Path structure: .../ModelName/Run_X/validation_results.json
            parts = filepath.split(os.sep)
            model_name = parts[-3]
            run_id = parts[-2]

            with open(filepath, 'r') as f:
                data = json.load(f)

            summary = data.get('summary_metrics', {})
            advanced = data.get('advanced_metrics', {})

            # Flatten the dictionary
            entry = {
                "Model": model_name,
                "Run": run_id,

                # Standard Metrics
                "Alignment Score": summary.get('avg_alignment_score'),
                "Precision": summary.get('avg_precision'),
                "Recall": summary.get('avg_recall'),

                # Advanced Metrics
                "Jaccard Index (Keywords)": advanced.get('keyword_jaccard'),
                "JS Divergence (Lower is Better)": advanced.get('js_divergence'),
                "Generated Total Assignments": advanced.get('generated_total_assignments'),
                "Generated Unique Permissions": advanced.get('generated_unique_permissions'),
                "Generated Reuse Rate": advanced.get('generated_reuse'),

                # Context Metrics (Optional, for reference)
                "GT Reuse Rate": advanced.get('ground_truth_reuse')
            }
            all_data.append(entry)

        except Exception as e:
            print(f"Error reading {filepath}: {e}")

    # 3. Create DataFrame
    df = pd.DataFrame(all_data)

    # Save raw detailed data
    raw_output = os.path.join(RESULTS_DIR, "detailed_raw_metrics.csv")
    df.to_csv(raw_output, index=False)
    print(f"\nSaved raw run details to: {raw_output}")

    # 4. Group by Model and Calculate Stats
    # We want Mean (Avg) and Std (Variance/Stability)
    numeric_cols = [
        "Alignment Score", "Precision", "Recall",
        "Jaccard Index (Keywords)", "JS Divergence (Lower is Better)", "Generated Total Assignments",
        "Generated Unique Permissions", "Generated Reuse Rate"
    ]

    # Check if we have data
    if df.empty:
        print("DataFrame is empty. No valid data extracted.")
        return

    grouped = df.groupby("Model")[numeric_cols].agg(['mean', 'std'])

    # Round for readability
    grouped = grouped.round(4)

    # 5. Display and Save
    print("\n" + "=" * 80)
    print("FINAL MODEL COMPARISON (Mean ± Std Dev)")
    print("=" * 80)

    # Formatting for cleaner print output
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    print(grouped)

    # Save to CSV
    output_path = os.path.join(RESULTS_DIR, OUTPUT_FILE)
    grouped.to_csv(output_path)
    print(f"\n✅ Final comparison report saved to: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate multi-model generator experiments")
    parser.add_argument("--config-name", default="experiments",
                        help="name of the experiment config whose results to analyse (default: experiments)")
    args = parser.parse_args()
    RESULTS_DIR = os.path.join(OUTPUT_DIR, args.config_name, "Experiment_Results")
    analyze()