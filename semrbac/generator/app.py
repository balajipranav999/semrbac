"""
================================================================================
app.py

This is the Streamlit Web UI for the Azure Role Generation Pipeline.
It imports the pipeline classes and runs them based on user input.
================================================================================
"""

import streamlit as st
import os
import json
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

# Import all our pipeline modules
from config import config  # Import the shared config instance
from utils_data import load_ground_truth_roles
import knowledge_base_builder
from llm_generator import LLMGenerator
from pipeline_namespace import NamespacePipeline
from pipeline_validation import ValidationPipeline
from report_generator import ReportGenerator


def save_uploaded_file(uploaded_file, target_path):
    """Saves an uploaded file to a target path on disk."""
    try:
        with open(target_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        return True
    except Exception as e:
        st.error(f"Error saving file {uploaded_file.name}: {e}")
        return False


def main_app():
    """Defines the Streamlit application UI and logic."""
    st.set_page_config(page_title="Azure Role Pipeline", layout="wide")
    st.title("🤖 Azure Role Generation & Validation Pipeline")

    # --- 0. INITIALIZE SESSION STATE (The Fix) ---
    # We use this to remember if the pipeline ran and to store results across reruns
    if 'pipeline_ran' not in st.session_state:
        st.session_state['pipeline_ran'] = False
    if 'validation_results' not in st.session_state:
        st.session_state['validation_results'] = {}

    # --- 1. SIDEBAR CONFIGURATION ---
    st.sidebar.title("⚙️ Configuration")

    st.sidebar.header("Core Settings")
    strategy = st.sidebar.selectbox(
        "Generation Strategy",
        ('rag-few-shot', 'rag', 'few-shot'),
        index=0
    )
    llm_model = st.sidebar.text_input(
        "LLM Model Name (Ollama)",
        config.LLM_MODEL_NAME
    )
    num_roles = st.sidebar.slider(
        "Number of Roles to Process",
        min_value=1,
        max_value=150,
        value=config.NUM_ROLES_FOR_NAMESPACE,
        help="Number of roles to use for building the namespace."
    )

    st.sidebar.header("File Uploads")
    desc_file = st.sidebar.file_uploader(
        "1. Role Descriptions (.csv)",
        type="csv"
    )
    perm_file = st.sidebar.file_uploader(
        "2. Permission Assignments (.csv)",
        type="csv"
    )

    # Conditional UI for RAG
    pdf_file = None
    if 'rag' in strategy:
        st.sidebar.info("RAG strategy requires a source PDF.")
        pdf_file = st.sidebar.file_uploader(
            "3. RAG Source PDF",
            type="pdf"
        )

    # --- Advanced Settings ---
    with st.sidebar.expander("Advanced Settings"):
        sbert_model = st.text_input(
            "SBERT Model",
            config.SBERT_MODEL_NAME
        )
        dedup_thresh = st.slider(
            "Deduplication Threshold",
            0.0, 1.0, config.DEDUPLICATION_THRESHOLD, 0.05
        )
        report_thresh = st.slider(
            "Report Highlight Threshold",
            0.0, 1.0, config.REPORT_HIGHLIGHT_THRESHOLD, 0.05
        )
        if 'rag' in strategy:
            st.markdown("---")
            st.markdown("**RAG Settings**")
            chunk_size = st.number_input(
                "Chunk Size (sentences)",
                1, 10, config.KB_CHUNK_SIZE
            )
            chunk_overlap = st.number_input(
                "Chunk Overlap (sentences)",
                0, 5, config.KB_CHUNK_OVERLAP
            )

    # --- 2. EXECUTION LOGIC ---
    # We separate the "Button Click" from the "Result Display"

    start_pipeline = st.button("🚀 Generate and Validate Pipeline")

    if start_pipeline:
        # Reset state at start of new run
        st.session_state['pipeline_ran'] = False
        st.session_state['validation_results'] = {}

        # --- A. Validation ---
        if not desc_file or not perm_file:
            st.error("Error: Please upload both the Role Description and Permission Assignment CSV files.")
            st.stop()
        if 'rag' in strategy and not pdf_file:
            st.error("Error: RAG strategy is selected, but no PDF file was uploaded.")
            st.stop()

        # --- B. Save Files & Update Config ---
        with st.status("Updating configuration and saving files...", expanded=True) as status:
            # Uploaded files are saved to outputs/generator/uploads/ so the released data in data/azure/ is untouched.
            os.makedirs(config.UPLOAD_DIR, exist_ok=True)
            config.ROLES_DESCRIPTION_FILE = os.path.join(config.UPLOAD_DIR, "Azure_Roles_Description.csv")
            config.PERMISSION_ASSIGNMENT_FILE = os.path.join(config.UPLOAD_DIR, "Azure_Permission_Assignment.csv")
            save_uploaded_file(desc_file, config.ROLES_DESCRIPTION_FILE)
            save_uploaded_file(perm_file, config.PERMISSION_ASSIGNMENT_FILE)
            st.write(f"Saved: {config.ROLES_DESCRIPTION_FILE}")
            st.write(f"Saved: {config.PERMISSION_ASSIGNMENT_FILE}")

            if pdf_file:
                config.PDF_SOURCE_FILE = os.path.join(config.UPLOAD_DIR, "graph-api.pdf")
                save_uploaded_file(pdf_file, config.PDF_SOURCE_FILE)
                st.write(f"Saved: {config.PDF_SOURCE_FILE}")
                config.KB_CHUNK_SIZE = chunk_size
                config.KB_CHUNK_OVERLAP = chunk_overlap

            # Update the *single* config instance
            config.GENERATION_STRATEGY = strategy
            config.LLM_MODEL_NAME = llm_model
            config.NUM_ROLES_FOR_NAMESPACE = num_roles
            config.SBERT_MODEL_NAME = sbert_model
            config.DEDUPLICATION_THRESHOLD = dedup_thresh
            config.REPORT_HIGHLIGHT_THRESHOLD = report_thresh

            st.write(f"Strategy set to: {config.GENERATION_STRATEGY}")
            st.write(f"Num roles set to: {config.NUM_ROLES_FOR_NAMESPACE}")
            status.update(label="Configuration updated!", state="complete")

        # --- C. Run Pipeline ---
        try:
            # 1. Load SBERT
            with st.spinner("Loading SBERT model... (This may take a moment)"):
                sbert_model_instance = SentenceTransformer(config.SBERT_MODEL_NAME)

            # 2. Load GT Roles
            with st.spinner("Loading ground truth roles..."):
                all_roles_data = load_ground_truth_roles(
                    config.ROLES_DESCRIPTION_FILE,
                    config.PERMISSION_ASSIGNMENT_FILE
                )
                if not all_roles_data:
                    st.error("Failed to load ground truth roles.")
                    st.stop()

            # 3. Load/Build Knowledge Base
            kb_chunks, kb_embeddings = None, None
            if 'rag' in strategy:
                with st.status("Loading/Building Knowledge Base...", expanded=True) as status:
                    kb_chunks_exist = os.path.exists(config.KNOWLEDGE_BASE_CHUNKS)
                    kb_embeds_exist = os.path.exists(config.KNOWLEDGE_BASE_EMBEDDINGS)

                    if not kb_chunks_exist or not kb_embeds_exist:
                        st.write("KB not found. Building from PDF...")
                        knowledge_base_builder.build()
                    else:
                        st.write("Found existing KB files.")

                    with open(config.KNOWLEDGE_BASE_CHUNKS, "r", encoding='utf-8') as f:
                        kb_chunks = json.load(f)
                    kb_embeds_cpu = np.load(config.KNOWLEDGE_BASE_EMBEDDINGS)
                    kb_embeddings = torch.from_numpy(kb_embeds_cpu).to(sbert_model_instance.device)
                    status.update(label="Knowledge Base Loaded!", state="complete")

            # 4. Instantiate Generator
            generator = LLMGenerator(
                config,
                sbert_model=sbert_model_instance,
                all_roles_data=all_roles_data,
                kb_chunks=kb_chunks,
                kb_embeddings=kb_embeddings
            )

            # 5. Run Namespace Pipeline
            with st.status("Running Namespace Pipeline (Phases 1-3)...", expanded=True):
                ns_pipeline = NamespacePipeline(config, sbert_model_instance, generator, all_roles_data)
                ns_pipeline.run()
                st.write("✅ Namespace and Standardized Map created.")
                status.update(label="Namespace Pipeline Complete!", state="complete")

            # 6. Run Validation Pipeline
            with st.status("Running Validation Pipeline...", expanded=True):
                validator = ValidationPipeline(config, sbert_model_instance)
                validation_results = validator.run()
                if not validation_results:
                    st.error("Validation pipeline failed to produce results.")
                    st.stop()

                # STORE RESULTS IN SESSION STATE
                st.session_state['validation_results'] = validation_results

                st.write("✅ Validation and Metrics calculated.")
                status.update(label="Validation Pipeline Complete!", state="complete")

            # 7. Run Report Generator
            with st.status("Generating PDF Report...", expanded=True):
                reporter = ReportGenerator(config, sbert_model_instance)
                reporter.create_report()
                st.write("✅ PDF Report generated.")
                status.update(label="Report Generation Complete!", state="complete")

            # Mark pipeline as finished in session state
            st.session_state['pipeline_ran'] = True

        except Exception as e:
            st.error(f"An unexpected error occurred during the pipeline: {e}")
            st.exception(e)

    # --- 3. RESULT DISPLAY ---
    # This block is OUTSIDE the button check.
    # It checks session_state, so it runs on every refresh (including after download clicks)
    if st.session_state.get('pipeline_ran'):
        st.success("🎉 Pipeline Finished Successfully!")
        st.header("Results")

        # Retrieve results from session state
        validation_results = st.session_state['validation_results']
        summary = validation_results.get("summary_metrics", {})

        col1, col2, col3 = st.columns(3)
        col1.metric("Avg. Alignment Score", f"{summary.get('avg_alignment_score', 0):.4f}")
        col2.metric("Avg. Precision", f"{summary.get('avg_precision', 0):.2%}")
        col3.metric("Avg. Recall", f"{summary.get('avg_recall', 0):.2%}")

        # Provide download buttons
        st.header("Downloads")
        col1, col2, col3 = st.columns(3)

        # Note: We open files here every time the app reruns to populate the buttons
        try:
            with open(config.VALIDATION_REPORT_PDF, "rb") as f:
                col1.download_button(
                    label="⬇️ Download PDF Report",
                    data=f,
                    file_name="validation_report.pdf", # Hardcoded name or use config var
                    mime="application/pdf"
                )
        except FileNotFoundError:
            col1.warning("Report file not found.")

        try:
            with open(config.FINAL_ROLE_PERMISSION_MAP_FILE, "rb") as f:
                col2.download_button(
                    label="⬇️ Download Role Map (JSON)",
                    data=f,
                    file_name="role_permission_map.json",
                    mime="application/json"
                )
        except FileNotFoundError:
            col2.warning("JSON Map not found.")

        try:
            with open(config.CANONICAL_NAMESPACE_FILE, "rb") as f:
                col3.download_button(
                    label="⬇️ Download Namespace (CSV)",
                    data=f,
                    file_name="canonical_namespace.csv",
                    mime="text/csv"
                )
        except FileNotFoundError:
            col3.warning("Namespace CSV not found.")

if __name__ == "__main__":
    main_app()