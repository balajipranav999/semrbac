"""
================================================================================
run_experiments.py  (formerly test.py)

Experiment Runner for Azure Role Generation.

Features:
1. Multi-Model Support: Iterates through a list of Ollama models.
2. Stability Testing: Runs each model N times to measure variance.
3. State Persistence: Skips runs that already have a results file (resume capability).
4. Directory Management: Creates neat `Results/<Model>/Run_X/` folders.
5. Final Comparison: Aggregates metrics into a CSV report.
================================================================================
"""

import argparse
import os
import json
import pandas as pd
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

# Import core pipeline components
from config import config
from utils_data import load_ground_truth_roles
from llm_generator import LLMGenerator
from pipeline_namespace import NamespacePipeline
from pipeline_validation import ValidationPipeline
import knowledge_base_builder

# --- EXPERIMENT CONFIGURATION ---
# Models and run counts come from config.EXPERIMENT_MODELS / EXPERIMENT_RUNS_PER_MODEL,
# normally set via --config configs/generator/experiments.json.


def run_experiment():
    MODELS_TO_TEST = list(config.EXPERIMENT_MODELS)
    NUM_RUNS_PER_MODEL = int(config.EXPERIMENT_RUNS_PER_MODEL)
    BASE_RESULTS_DIR = os.path.join(config.OUTPUT_DIR, "Experiment_Results")
    print("==================================================")
    print("      STARTING MULTI-MODEL EXPERIMENT RUNNER      ")
    print("==================================================")

    # --- 1. GLOBAL SETUP (Load Heavy Resources Once) ---

    # Create Base Directory
    os.makedirs(BASE_RESULTS_DIR, exist_ok=True)

    # Load SBERT (Heavy, load once)
    print(f"\n[Global Init] Loading SBERT model: {config.SBERT_MODEL_NAME}")
    sbert_model = SentenceTransformer(config.SBERT_MODEL_NAME)

    # Load Ground Truth (Load once)
    print("[Global Init] Loading Ground Truth Data...")
    all_roles_data = load_ground_truth_roles(
        config.ROLES_DESCRIPTION_FILE,
        config.PERMISSION_ASSIGNMENT_FILE
    )
    if not all_roles_data:
        print("CRITICAL ERROR: Could not load ground truth. Exiting.")
        return

    # Load/Build RAG Knowledge Base (Load once)
    kb_chunks, kb_embeddings = None, None
    if 'rag' in config.GENERATION_STRATEGY:
        print("[Global Init] Checking RAG Knowledge Base...")
        if not os.path.exists(config.KNOWLEDGE_BASE_CHUNKS):
            print("  -> Building Knowledge Base...")
            knowledge_base_builder.build()

        # Load into memory
        with open(config.KNOWLEDGE_BASE_CHUNKS, "r", encoding='utf-8') as f:
            kb_chunks = json.load(f)
        kb_embeds_cpu = np.load(config.KNOWLEDGE_BASE_EMBEDDINGS)
        kb_embeddings = torch.from_numpy(kb_embeds_cpu).to(sbert_model.device)
        print(f"  -> RAG Data Loaded ({len(kb_chunks)} chunks).")

    # --- 2. THE EXPERIMENT LOOP ---

    aggregated_metrics = []

    for model_name in MODELS_TO_TEST:
        for run_idx in range(1, NUM_RUNS_PER_MODEL + 1):

            # Define specific output directory for this run
            run_dir = os.path.join(BASE_RESULTS_DIR, model_name, f"Run_{run_idx}")
            final_result_file = os.path.join(run_dir, "validation_results.json")

            print(f"\n--------------------------------------------------")
            print(f"Model: {model_name} | Run: {run_idx}/{NUM_RUNS_PER_MODEL}")
            print(f"Target Dir: {run_dir}")

            # --- A. STATE PERSISTENCE CHECK ---
            if os.path.exists(final_result_file):
                print(f"✅ Found existing results. Skipping execution.")
                # Load the existing data for the final report
                try:
                    with open(final_result_file, 'r') as f:
                        data = json.load(f)
                    summary = data.get('summary_metrics', {})
                    aggregated_metrics.append({
                        "Model": model_name,
                        "Run": run_idx,
                        **summary,
                        "status": "cached"
                    })
                except Exception as e:
                    print(f"Error reading cached file: {e}")
                continue

            # --- B. CONFIGURE PIPELINE FOR THIS SPECIFIC RUN ---
            # Ensure directory exists
            os.makedirs(run_dir, exist_ok=True)
            drafts_dir = os.path.join(run_dir, "drafts")
            os.makedirs(drafts_dir, exist_ok=True)

            # !!! DYNAMICALLY OVERRIDE CONFIG !!!
            config.LLM_MODEL_NAME = model_name
            config.DRAFT_PERMISSIONS_DIR = drafts_dir
            config.CANONICAL_NAMESPACE_FILE = os.path.join(run_dir, "namespace.csv")
            config.FINAL_ROLE_PERMISSION_MAP_FILE = os.path.join(run_dir, "role_map.json")
            config.VALIDATION_RESULTS_JSON = final_result_file  # Override the default property logic
            # Note: We won't generate PDFs here to save time/space, but you could override that too.

            # --- C. EXECUTION ---
            try:
                # 1. Instantiate Generator
                generator = LLMGenerator(
                    config,
                    sbert_model=sbert_model,
                    all_roles_data=all_roles_data,
                    kb_chunks=kb_chunks,
                    kb_embeddings=kb_embeddings
                )

                # 2. Run Namespace Pipeline
                print("  -> Phase 1: Building Namespace...")
                ns_pipeline = NamespacePipeline(config, sbert_model, generator, all_roles_data)
                # We need to suppress the massive print output from the pipeline for cleaner logs
                ns_pipeline.run()

                # 3. Run Validation Pipeline
                print("  -> Phase 2: Validating...")
                validator = ValidationPipeline(config, sbert_model)
                # The validator reads from the config paths we just set
                results = validator.run()

                if results:
                    summary = results.get('summary_metrics', {})
                    aggregated_metrics.append({
                        "Model": model_name,
                        "Run": run_idx,
                        **summary,
                        "status": "new"
                    })
                    print(f"  -> Done. Precision {summary.get('avg_precision', 0):.4f}, "
                          f"recall {summary.get('avg_recall', 0):.4f}, F1 {summary.get('avg_f1', 0):.4f}")

            except Exception as e:
                print(f"!! RUN FAILED: {e}")
                import traceback
                traceback.print_exc()

    # --- 3. FINAL COMPARISON REPORT ---

    print("\n==================================================")
    print("      EXPERIMENT COMPLETE - GENERATING REPORT     ")
    print("==================================================")

    if aggregated_metrics:
        df = pd.DataFrame(aggregated_metrics)

        # Save raw data
        raw_path = os.path.join(BASE_RESULTS_DIR, "all_runs_raw.csv")
        df.to_csv(raw_path, index=False)
        print(f"Raw data saved to: {raw_path}")

        # Calculate Averages per Model
        # Select only numeric columns for grouping to avoid errors
        numeric_cols = ['avg_precision', 'avg_recall', 'avg_f1']
        summary_df = df.groupby('Model')[numeric_cols].agg(['mean', 'std'])

        summary_path = os.path.join(BASE_RESULTS_DIR, "final_model_comparison.csv")
        summary_df.to_csv(summary_path)

        print("\nFinal Model Comparison:")
        print(summary_df)
        print(f"\nSummary saved to: {summary_path}")
    else:
        print("No metrics collected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SemRBAC multi-model generator experiments")
    parser.add_argument("--config", default=os.path.join("configs", "generator", "experiments.json"),
                        help="JSON config (default: configs/generator/experiments.json)")
    args = parser.parse_args()
    config.load_json(args.config)
    run_experiment()