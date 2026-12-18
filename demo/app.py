"""
================================================================================
SemRBAC demo (Streamlit). Needs no API key and no model download.

    pip install -r demo/requirements.txt
    streamlit run demo/app.py

Two tabs:
    1. Mine roles               modified vs unmodified metric, compared with Azure's own roles
    2. Generated roles          browse the saved generator runs in data/synthetic/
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

from semrbac.shared import DATA_DIR                                            # noqa: E402
from semrbac.evaluate.report import evaluate_roles, summary_row               # noqa: E402
from semrbac.miner import embeddings, modified, unmodified                     # noqa: E402
from semrbac.miner.common import load_data                                    # noqa: E402

st.set_page_config(page_title="SemRBAC demo", layout="wide")
st.title("SemRBAC demo")
st.caption("Semantically-aware role mining and role generation. "
           "This demo uses TF-IDF vectors, so it runs anywhere without a model download; "
           "the full setting uses Sentence-BERT.")

tab_mine, tab_generated = st.tabs(["1. Mine roles", "2. Generated roles"])


# =============================================================================
# 1. MINER: MODIFIED VS UNMODIFIED METRIC, COMPARED WITH AZURE ROLES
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
# 2. SAVED GENERATOR RUN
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
