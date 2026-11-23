"""
================================================================================
main.py  -  command line for the role generator

    python semrbac/generator/main.py              generate, then validate
    python semrbac/generator/main.py generate     generation only (reads no real permissions)
    python semrbac/generator/main.py validate     validate the saved role maps
    python semrbac/generator/main.py validate --generated my_roles.json
    python semrbac/generator/main.py build-kb     (re)build the knowledge base

Settings are in config.py. Everything is written to outputs/generator/.
The functions below are also used by app.py and test.py.
================================================================================
"""

import argparse
import os

from config import config
from utils_data import (ground_truth_counts, knowledge_base_exists, load_knowledge_base, load_role_counts,
                        load_role_descriptions, load_role_permissions)


def load_sbert(cfg, log=print):
    from sentence_transformers import SentenceTransformer
    log(f"Loading Sentence-BERT model '{cfg.SBERT_MODEL_NAME}'...")
    return SentenceTransformer(cfg.SBERT_MODEL_NAME)


def load_or_build_knowledge_base(cfg, sbert_model, log=print):
    if not knowledge_base_exists(cfg):
        import knowledge_base_builder
        log("Knowledge base not found; building it.")
        knowledge_base_builder.build(cfg, sbert_model, log)
    entries, embeddings = load_knowledge_base(cfg.KNOWLEDGE_BASE_CHUNKS, cfg.KNOWLEDGE_BASE_EMBEDDINGS)
    log(f"Knowledge base: {len(entries)} entries")
    return entries, embeddings


def permission_counts(cfg, log=print):
    """{role: number of permissions} for PERMISSION_COUNT_MODE "per-role"; None for the other modes."""
    if cfg.PERMISSION_COUNT_MODE != "per-role":
        return None
    if cfg.PERMISSION_COUNTS is not None:              # given directly (the web UI); the source is only recorded
        return dict(cfg.PERMISSION_COUNTS)
    if cfg.PERMISSION_COUNT_SOURCE == "ground-truth":
        log("Counts per role: the number of real permissions in the ground truth (counts only).")
        return ground_truth_counts(cfg.GROUND_TRUTH_FILE)
    if cfg.PERMISSION_COUNT_SOURCE == "roles-file":
        counts = load_role_counts(cfg.ROLES_FILE)
        if not counts:
            raise ValueError("PERMISSION_COUNT_SOURCE 'roles-file' needs a count column in ROLES_FILE "
                             "(e.g. role,description,count).")
        return counts
    return {}


def run_generation(cfg, sbert_model, roles=None, log=print, progress=None, api_key=None):
    """Generation pipeline. api_key overrides the provider's environment variable.
    -> {role: [permissions]}."""
    from llm_generator import LLMGenerator
    from pipeline_generation import GenerationPipeline

    cfg.validate()
    roles = roles or load_role_descriptions(cfg.ROLES_FILE)
    counts = permission_counts(cfg, log)
    if counts is not None:
        cfg.PERMISSION_COUNTS = {r: counts[r] for r in roles if r in counts}   # recorded with the settings
    examples = load_role_permissions(cfg.EXAMPLES_FILE) if cfg.uses_examples else None
    kb_entries, kb_embeddings = (None, None)
    if cfg.uses_knowledge_base:
        kb_entries, kb_embeddings = load_or_build_knowledge_base(cfg, sbert_model, log)

    generator = LLMGenerator(cfg, sbert_model, examples=examples, role_descriptions=roles,
                             kb_entries=kb_entries, kb_embeddings=kb_embeddings, log=log, api_key=api_key,
                             counts=counts)
    generator.connect()
    return GenerationPipeline(cfg, sbert_model, generator, roles, log).run(progress)


def run_validation(cfg, sbert_model, generated_file=None, with_report=True, log=print):
    """Validation pipeline for the generated role map (or generated_file). -> {label: results}."""
    from pipeline_validation import ValidationPipeline
    from report_generator import ReportGenerator

    ground_truth = load_role_permissions(cfg.GROUND_TRUTH_FILE)
    jobs = [(generated_file or cfg.FINAL_ROLE_PERMISSION_MAP_FILE, cfg.VALIDATION_RESULTS_JSON,
             cfg.VALIDATION_REPORT_PDF, "llm" if not generated_file else os.path.basename(generated_file))]

    all_results = {}
    for role_map_file, results_file, report_file, label in jobs:
        if not os.path.exists(role_map_file):
            log(f"!! {role_map_file} not found; run the generation first.")
            continue
        results = ValidationPipeline(cfg, sbert_model, role_map_file, results_file, label, log).run(ground_truth)
        if results:
            all_results[label] = results
            if with_report:
                ReportGenerator(cfg, sbert_model, results_file, report_file, log).create_report()
    return all_results


def main():
    parser = argparse.ArgumentParser(description="RBAC role generator")
    parser.add_argument("step", nargs="?", default="all", choices=["all", "generate", "validate", "build-kb"])
    parser.add_argument("--generated", help="validate this role map (JSON {role: [permissions]}) instead")
    args = parser.parse_args()

    sbert_model = load_sbert(config)
    if args.step == "build-kb":
        import knowledge_base_builder
        knowledge_base_builder.build(config, sbert_model)
        return
    if args.step in ("all", "generate"):
        run_generation(config, sbert_model)
    if args.step in ("all", "validate"):
        for label, results in run_validation(config, sbert_model, args.generated).items():
            s = results["summary_metrics"]
            print(f"{label:>20}: alignment {s['avg_alignment_score']:.4f}  precision {s['avg_precision']:.2%}  "
                  f"recall {s['avg_recall']:.2%}  ({s['roles_compared']} roles)")


if __name__ == "__main__":
    main()
