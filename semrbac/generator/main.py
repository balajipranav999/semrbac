"""
================================================================================
main.py  -  command line for the RBAC Role Permission Generator (role-permission) and its
            optional UA generator (synthetic users)

    python semrbac/generator/main.py              RBAC Role Permission Generator, PA validation, then UA generator
    python semrbac/generator/main.py generate     RBAC Role Permission Generator only (reads no real permissions)
    python semrbac/generator/main.py validate     PA validation of the saved role maps
    python semrbac/generator/main.py validate --generated my_roles.json
    python semrbac/generator/main.py assign       UA generator: give synthetic users the generated roles (UA, UPA)
    python semrbac/generator/main.py assign --generated my_roles.json --users 200 --method llm
    python semrbac/generator/main.py build-kb     (re)build the knowledge base

Settings are in config.py. Everything is written to outputs/generator/
(the user assignment to outputs/generator/assignment/).
The functions below are also used by app.py and test.py.
================================================================================
"""

import argparse
import os

from config import config
from utils_data import (knowledge_base_exists, load_knowledge_base, load_role_counts,
                        load_role_descriptions, load_role_map, load_role_permissions, load_user_assignments)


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
    counts = _file_counts(cfg, log)
    cap = getattr(cfg, "PERMISSION_COUNT_CAP", None)
    if cap:
        log(f"Counts above {cap} are lowered to {cap} (PERMISSION_COUNT_CAP).")
        counts = {role: min(n, int(cap)) for role, n in counts.items()}
    return counts


def _file_counts(cfg, log=print):
    if cfg.PERMISSION_COUNT_SOURCE == "ground-truth":
        log(f"Counts per role: the number of real permissions of each role, from {cfg.COUNTS_FILE}.")
        counts = load_role_counts(cfg.COUNTS_FILE)
        if not counts:
            raise ValueError("PERMISSION_COUNT_SOURCE 'ground-truth' needs COUNTS_FILE with a role and a count "
                             "column (e.g. role,count).")
        return counts
    if cfg.PERMISSION_COUNT_SOURCE == "roles-file":
        counts = load_role_counts(cfg.ROLES_FILE)
        if not counts:
            raise ValueError("PERMISSION_COUNT_SOURCE 'roles-file' needs a count column in ROLES_FILE "
                             "(e.g. role,description,count).")
        return counts
    return {}


def run_generation(cfg, sbert_model, roles=None, log=print, progress=None, api_key=None):
    """RBAC Role Permission Generator (role-permission). api_key overrides the provider's environment variable.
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

    # Descriptions of the example roles too, not only of the roles being generated (with NUM_ROLES set,
    # an example role outside the first N roles would otherwise be shown, and compared, without one).
    descriptions = roles
    if cfg.uses_examples:
        descriptions = {**load_role_descriptions(cfg.ROLES_FILE), **roles}
    generator = LLMGenerator(cfg, sbert_model, examples=examples, role_descriptions=descriptions,
                             kb_entries=kb_entries, kb_embeddings=kb_embeddings, log=log, api_key=api_key,
                             counts=counts)
    generator.connect()
    return GenerationPipeline(cfg, sbert_model, generator, roles, log).run(progress)


def run_validation(cfg, sbert_model, generated_file=None, with_report=True, log=print):
    """PA validation of the generated role map (or generated_file). -> {label: results}."""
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


def run_assignment(cfg, sbert_model, role_map=None, role_map_file=None, reference_file=None, log=print,
                   progress=None, api_key=None, llm_call=None):
    """User assignment for a role map (default: the generated one), compared with reference_file
    (the Azure user-role assignment data). -> results of AssignmentPipeline.run."""
    from pipeline_assignment import AssignmentPipeline

    if role_map is None:
        path = role_map_file or cfg.FINAL_ROLE_PERMISSION_MAP_FILE
        if not os.path.exists(path):
            raise FileNotFoundError(f"{path} not found; run the generation first.")
        role_map = load_role_map(path)
    reference = load_user_assignments(reference_file) if reference_file else None
    pipeline = AssignmentPipeline(cfg, sbert_model, role_map, log, api_key=api_key, llm_call=llm_call)
    return pipeline.run(reference, progress)


def print_assignment(result):
    s = result["stats"]
    print(f"{'assignment':>20}: {s['users']} users, {s['roles']} roles, {s['avg_roles_per_user']} roles per user, "
          f"{s['avg_users_per_role']} users per role, {len(s['roles_without_users'])} roles without users")
    comparison = result.get("comparison")
    if comparison and comparison.get("shared_roles"):
        print(f"{'vs real UA':>20}: {comparison['shared_roles']} shared roles, popularity Spearman "
              f"{comparison['role_popularity_spearman']}, distribution distance "
              f"{comparison['role_distribution_distance']}, co-assigned pairs Jaccard "
              f"{comparison['co_assigned_pairs_jaccard']}")
    elif comparison:
        print(f"{'vs real UA':>20}: {comparison.get('note')}")


def main():
    parser = argparse.ArgumentParser(description="RBAC Role Permission Generator (PA), with optional synthetic users (UA)")
    parser.add_argument("step", nargs="?", default="all", choices=["all", "generate", "validate", "assign", "build-kb"])
    parser.add_argument("--generated", help="validate / assign this role map (JSON {role: [permissions]}) instead")
    parser.add_argument("--users", type=int, help=f"assign: number of users (default {config.NUM_USERS})")
    parser.add_argument("--method", choices=["cluster", "llm", "random"], help=f"assign: UA method (default {config.UA_METHOD})")
    parser.add_argument("--reference", help="assign: real user assignments to compare with "
                                            "(default UA_REFERENCE_FILE; 'none' = no comparison)")
    args = parser.parse_args()
    if args.users:
        config.NUM_USERS = args.users
    if args.method:
        config.UA_METHOD = args.method
    reference = config.UA_REFERENCE_FILE if args.reference is None else args.reference
    reference = None if not reference or reference.lower() == "none" else reference
    if reference and not os.path.exists(reference):
        print(f"!! {reference} not found; the user assignment is not compared with real data.")
        reference = None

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
            print(f"{label:>20}: precision {s['avg_precision']:.4f}  "
                  f"recall {s['avg_recall']:.4f}  F1 {s['avg_f1']:.4f}  "
                  f"({s['roles_compared']} roles)")
    if args.step in ("all", "assign"):
        print_assignment(run_assignment(config, sbert_model, role_map_file=args.generated, reference_file=reference))


if __name__ == "__main__":
    main()
