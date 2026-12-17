"""
================================================================================
SemRBAC demo (Streamlit). Needs no API key and no model download.

    pip install -r demo/requirements.txt
    streamlit run demo/app.py

Three tabs:
  1. Review a role catalogue  the annotator on Azure, AWS or your own CSV
  2. Mine roles               modified vs unmodified metric, compared with Azure's own roles
  3. Generated roles          browse the saved generator runs in data/synthetic/
================================================================================
"""

import json
import os
import sys

import pandas as pd
import streamlit as st

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from semrbac import annotate                                                  # noqa: E402
from semrbac.shared import (DATA_DIR, PERMISSION_COLUMNS, load_permissions,     # noqa: E402
                          load_role_descriptions)
from semrbac.evaluate.report import evaluate_roles, summary_row               # noqa: E402
from semrbac.miner import embeddings, modified, unmodified                     # noqa: E402
from semrbac.miner.common import load_data                                    # noqa: E402

DATASETS = {
    "Azure (115 Entra built-in roles)": (os.path.join(DATA_DIR, "azure", "Azure_Permission_Assignment.csv"),
                                         os.path.join(DATA_DIR, "azure", "Azure_Roles_Description.csv")),
    "AWS (20 managed policies)": (os.path.join(DATA_DIR, "aws", "AWS_Permission_Assignment.csv"),
                                  os.path.join(DATA_DIR, "aws", "AWS_Role_Descriptions.csv")),
}

st.set_page_config(page_title="SemRBAC demo", layout="wide")
st.title("SemRBAC demo")
st.caption("Semantically-aware role mining, role annotation and role generation. "
           "This demo uses TF-IDF vectors, so it runs anywhere without a model download; "
           "the full setting uses Sentence-BERT.")

tab_annotate, tab_mine, tab_generated = st.tabs(["1. Review a role catalogue", "2. Mine roles", "3. Generated roles"])


# =============================================================================
# 1. ANNOTATOR
# =============================================================================

@st.cache_data(show_spinner=False)
def score_catalogue(permissions: pd.DataFrame, role_text: dict, broad_min: int):
    config = annotate.Config()
    config.EMBEDDING_BACKEND, config.EMBEDDING_MODEL = "tfidf", None
    config.BROAD_MIN_PERMISSIONS = broad_min
    table, cutoffs = annotate.annotate_catalogue(permissions, role_text, config)
    return table, annotate.summarise(table, cutoffs)


with tab_annotate:
    st.write("Every role gets a **cohesion** score (do its permissions belong together?), a **purpose "
             "alignment** score (do they match the role's description?), HIGH/MID/LOW tiers, and flags "
             "for an auditor to look at.")
    source = st.radio("Catalogue", list(DATASETS) + ["Upload my own"], horizontal=True)
    permissions, role_text = None, {}
    if source == "Upload my own":
        st.write("Permissions CSV: columns `role`, `permission`, `description` (one row per role-permission pair). "
                 "Role descriptions CSV (optional): role name, then description.")
        perm_file = st.file_uploader("Permissions CSV", type="csv")
        role_file = st.file_uploader("Role descriptions CSV (optional)", type="csv")
        if perm_file is not None:
            permissions = pd.read_csv(perm_file).rename(columns=PERMISSION_COLUMNS)
            missing = {"Role", "Permission", "description"} - set(permissions.columns)
            if missing:
                st.error(f"Missing columns: {sorted(missing)}")
                permissions = None
            else:
                permissions = permissions[["Role", "Permission", "description"]].dropna(subset=["Role", "Permission"])
        if role_file is not None:
            role_text = load_role_descriptions(role_file)
    else:
        perm_path, role_path = DATASETS[source]
        permissions, role_text = load_permissions(perm_path), load_role_descriptions(role_path)

    broad_min = st.slider("A role counts as 'broad' from this many permissions (with LOW cohesion)", 5, 100, 20)
    if permissions is not None:
        with st.spinner("Scoring roles..."):
            table, summary = score_catalogue(permissions, role_text, broad_min)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Roles", summary["roles"])
        c2.metric("Mean cohesion", summary["cohesion"]["mean"])
        c3.metric("Mean purpose alignment", summary["purpose_alignment"]["mean"])
        c4.metric("Flagged roles", int((table["flags"] != "").sum()))
        st.write("Flag counts:", summary["flags"] or "none")

        st.subheader("Roles to review")
        flagged = table[table["flags"] != ""].sort_values(["cohesion", "purpose_alignment"], na_position="last")
        st.dataframe(flagged[["role", "permissions", "cohesion", "purpose_alignment", "flags",
                              "least_aligned_permissions"]], width="stretch", hide_index=True)
        with st.expander("All roles"):
            st.dataframe(table, width="stretch", hide_index=True)
        st.download_button("Download role_scores.csv", table.to_csv(index=False), "role_scores.csv", "text/csv")


# =============================================================================
# 2. MINER: MODIFIED VS UNMODIFIED METRIC, COMPARED WITH AZURE ROLES
# =============================================================================

@st.cache_data(show_spinner=False)
def compare_methods(k: int, delta: float) -> pd.DataFrame:
    embeddings.use("tfidf")
    perm_assign_df, PD, UPA = load_data(os.path.join(DATA_DIR, "azure", "Azure_Permission_Assignment.csv"),
                                        os.path.join(DATA_DIR, "azure", "Azure_User_Assignment.csv"))
    vectors = embeddings.generate_permission_vectors(PD)
    rows = []
    for name, roles in [
        ("Semantic miner, modified metric (standard)",
         modified.semantic_role_miner(UPA, PD, num_clusters=k, deltal=delta)),
        ("Semantic miner, modified metric (global)",
         modified.semantic_role_miner_global(UPA, PD, num_clusters=k, deltal=delta)),
        ("Semantic miner, unmodified metric (standard)",
         unmodified.semantic_role_miner(UPA, PD, num_clusters=k, deltal=delta)),
        ("Semantic miner, unmodified metric (global)",
         unmodified.semantic_role_miner_global(UPA, PD, num_clusters=k, deltal=delta)),
        ("Azure roles (ground truth)",
         perm_assign_df.groupby('Role')['Permission'].apply(frozenset).tolist()),
    ]:
        numbers, _, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, name)
        rows.append({"method": name, **summary_row(numbers)})
    return pd.DataFrame(rows)


with tab_mine:
    st.write("Mines roles from the Azure user assignments (671 users) and "
             "compares the modified (semantic) metric with the unmodified (coverage-only) metric and with "
             "Azure's own roles, as in the original experiments. Higher cohesion = "
             "roles whose permissions belong together. A single-permission role counts as cohesion 1.0; "
             "cohesion_mean_multi_perm leaves those roles out.")
    c1, c2 = st.columns(2)
    k = c1.slider("Clusters (CHOSEN_K)", 2, 10, 5)
    delta = c2.slider("delta (allowed uncovered share)", 0.0, 0.5, 0.1, 0.05)
    if not os.path.exists(os.path.join(DATA_DIR, "azure", "Azure_User_Assignment.csv")):
        st.info("Needs data/azure/Azure_User_Assignment.csv, which is not in the public repository "
                "(available on request; see data/azure/Azure_User_Assignment.README.md).")
    elif st.button("Mine roles"):
        with st.spinner("Mining (this can take a few minutes)..."):
            st.dataframe(compare_methods(k, delta), width="stretch", hide_index=True)


# =============================================================================
# 3. SAVED GENERATOR RUN
# =============================================================================

with tab_generated:
    synthetic = os.path.join(DATA_DIR, "synthetic")
    runs = sorted(os.path.relpath(folder, synthetic).replace(os.sep, "/")
                  for folder, _, files in os.walk(synthetic)
                  if any(f.startswith("validation_results") and f.endswith(".json") for f in files))
    run = st.selectbox("Saved generator run", runs)
    run_dir = os.path.join(synthetic, run)
    results_file = next(f for f in os.listdir(run_dir) if f.startswith("validation_results") and f.endswith(".json"))
    with open(os.path.join(run_dir, results_file), encoding="utf-8") as f:
        results = json.load(f)
    m = results["summary_metrics"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Mean precision", round(m["avg_precision"], 3))
    c2.metric("Mean recall", round(m["avg_recall"], 3))
    c3.metric("Mean alignment", round(m["avg_alignment_score"], 3))

    per_role = results["detailed_results_by_role"]
    role = st.selectbox("Role", sorted(per_role))
    r = per_role[role]
    st.write(f"Precision **{r['precision']:.2f}**, recall **{r['recall']:.2f}**, "
             f"{r['Predicted Count']} generated vs {r['Ground Truth Count']} real permissions.")
    draft = os.path.join(run_dir, "drafts", f"{role}.txt")
    if os.path.exists(draft):
        with open(draft, encoding="utf-8") as f:
            st.text_area("Raw LLM draft", f.read(), height=180)
    st.dataframe(pd.DataFrame(r["Matched Pairs"]), width="stretch", hide_index=True)
    with st.expander("Real permissions the generator missed"):
        st.write(r["Unmatched Ground Truth"] or "none")
