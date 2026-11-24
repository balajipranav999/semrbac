"""
================================================================================
app.py  -  web UI of the role generator

    streamlit run semrbac/generator/app.py

The page shows the two pipelines, one below the other:

  1. Generation pipeline   role descriptions -> permissions, written by a
                           language model. Never reads the real permissions.
  2. Validation pipeline   optional: compares the generated roles with a real
                           role-permission file.

Below them, tabs show the generated roles, the validation results and the
knowledge base. The method overview and the disclaimer are at the bottom of the page.
Settings are in the sidebar. Inputs are uploaded; the bundled Azure files are
used only when "Use the sample data" is on.

Everything is written to outputs/generator/app/<session>/, one folder per browser
session (folders older than a day are removed); the released data is never changed.

Language models: Ollama by default, or OpenAI / Gemini with an API key from the
app secrets (OPENAI_API_KEY, GEMINI_API_KEY), the environment, or a field in the
sidebar that is kept for the session only.
================================================================================
"""

import copy
import os
import shutil
import time
import urllib.request
import uuid
from collections import Counter

import pandas as pd
import streamlit as st

import knowledge_base_builder
from config import COUNT_MODES, OUTPUT_DIR, PROVIDERS, STRATEGIES, Config
from main import run_generation, run_validation
from utils_data import (ground_truth_counts, knowledge_base_exists, load_knowledge_base, load_role_counts,
                        load_role_descriptions, load_role_permissions, safe_filename, top_k_entries)

DEFAULTS = Config()
APP_OUTPUT_DIR = os.path.join(OUTPUT_DIR, "app")
SESSION_MAX_AGE = 24 * 3600
PROVIDER_LABELS = {"ollama": "Ollama", "openai": "OpenAI", "gemini": "Gemini"}
STRATEGY_LABELS = {"zero-shot": "Zero-shot", "few-shot": "Few-shot", "rag": "RAG", "rag-few-shot": "RAG + few-shot"}
STRATEGY_HELP = {"zero-shot": "Role name and description only.",
                 "few-shot": "Adds a few example roles to show the expected style.",
                 "rag": "Adds the documented permissions closest to the role description.",
                 "rag-few-shot": "Adds both: example roles and documented permissions."}
COUNT_LABELS = {"auto": "Model decides", "fixed": "Fixed number", "range": "Range", "per-role": "Per role"}
COUNT_HELP = {"auto": "As many as the role needs, up to a maximum.",
              "fixed": "The same number for every role.",
              "range": "Between a minimum and a maximum.",
              "per-role": "Each role gets its own number. You see and edit them next to the roles."}
COUNT_SOURCE_LABELS = {"roles-file": "From my roles file", "ground-truth": "From the ground truth",
                       "manual": "Type them in"}
METHOD_LABELS = {"llm": "Language model"}

st.set_page_config(page_title="RBAC role generator", layout="wide")

DISCLAIMER_SHORT = ("Research prototype. Generated permissions are suggestions from a language model and can be "
                    "incomplete or wrong. Review them before you assign them to anyone.")

DISCLAIMER = """
- **Research prototype.** This tool supports research on role engineering. It is not a production access-control system.
- **Suggestions, not decisions.** The permissions are written by a language model. They can be incomplete, too broad, or simply wrong. A person who knows the platform must review every role before it is used, following least privilege.
- **Scores are not approval.** Validation measures the closeness of the wording to a reference set of roles. A high score does not mean that a role is safe or complete.
- **Your data.** With OpenAI or Gemini, role descriptions and the prompt are sent to that provider and its terms apply. With Ollama, everything stays on your machine. Uploaded files are kept only for your session.
- **No warranty.** The tool is provided as is. The bundled sample data is public documentation, used for demonstration only.
"""

GENERATION_STEPS = """
1. **Describe the roles.** Upload a CSV with a name and a short description for each role, and optionally its number of permissions.
2. **Choose the model input.** The strategy adds example roles, entries from your permission documentation, or both.
3. **Choose the number of permissions.** The model decides, a fixed number, a range, or a number per role.
4. **The model writes the permissions** of each role from its description.
5. **One wording per permission.** Permissions that mean the same thing get the same wording in every role.

The generation pipeline never sees the real permissions. Only *Per role, from the ground truth* uses their number, as the original study did. The settings file records this.
"""

VALIDATION_STEPS = """
1. **Upload the real roles** (the ground truth) for the same role names.
2. **Each generated permission is paired** with the real permission of the same role that is closest in meaning, at most once.
3. **The pairs are scored**, and the scores are summed up per role and overall.
"""

METRICS_HELP = """
| Number | Meaning |
|---|---|
| **Alignment** | Closeness in meaning of the paired permissions, from 0 to 1. The main quality number. |
| **Precision** | Share of the generated permissions that found a real partner. |
| **Recall** | Share of the real permissions that were generated. |
| **Generated / real per role** | Average list lengths. Precision and recall mostly follow these. |
| **Keyword Jaccard** | Overlap of the vocabulary of generated and real permissions. Higher = closer. |
| **JS divergence** | Difference in word use. Lower = closer. |
"""


# =============================================================================
# HELPERS
# =============================================================================

def session_dir():
    """Output folder of this browser session, so that users do not overwrite each other."""
    if "session_id" not in st.session_state:
        st.session_state["session_id"] = uuid.uuid4().hex[:12]
        remove_old_sessions()
    return os.path.join(APP_OUTPUT_DIR, st.session_state["session_id"])


def remove_old_sessions():
    if not os.path.isdir(APP_OUTPUT_DIR):
        return
    for name in os.listdir(APP_OUTPUT_DIR):
        path = os.path.join(APP_OUTPUT_DIR, name)
        if os.path.isdir(path) and time.time() - os.path.getmtime(path) > SESSION_MAX_AGE:
            shutil.rmtree(path, ignore_errors=True)


@st.cache_data(ttl=60, show_spinner=False)
def ollama_running():
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    host = host if host.startswith("http") else f"http://{host}"
    try:
        urllib.request.urlopen(f"{host.rstrip('/')}/api/tags", timeout=1)
        return True
    except Exception:
        return False


def configured_key(env_var):
    """API key from the app secrets or the environment, else None."""
    try:
        value = st.secrets.get(env_var)
    except Exception:                       # no secrets file
        value = None
    return value or os.environ.get(env_var) or None


@st.cache_resource(show_spinner="Loading the similarity model...")
def get_sbert(name):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


@st.cache_data(show_spinner=False)
def cached_kb(chunks_file, embeddings_file, mtime):
    return load_knowledge_base(chunks_file, embeddings_file)


@st.cache_data(show_spinner=False)
def cached_roles(path, mtime):
    return load_role_descriptions(path)


def kb_info(cfg):
    """-> (entries, embeddings) of the active knowledge base, or (None, None) if it is not built."""
    if not cfg.KB_SOURCE_FILE or not knowledge_base_exists(cfg):
        return None, None
    return cached_kb(cfg.KNOWLEDGE_BASE_CHUNKS, cfg.KNOWLEDGE_BASE_EMBEDDINGS,
                     os.path.getmtime(cfg.KNOWLEDGE_BASE_CHUNKS))


def save_upload(uploaded, name):
    folder = os.path.join(session_dir(), "uploads")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, "wb") as f:
        f.write(uploaded.getbuffer())
    return path


def input_file(label, key, sample_path, types, help_text, sample):
    """An upload field, or the bundled file when the sample data is on. -> path or None."""
    if sample:
        st.text_input(label, f"{os.path.basename(sample_path)}  (sample)", disabled=True, key=f"{key}_sample",
                      help=help_text)
        return sample_path
    uploaded = st.file_uploader(label, type=list(types), key=f"{key}_upload", help=help_text)
    return save_upload(uploaded, f"{key}{os.path.splitext(uploaded.name)[1]}") if uploaded else None


def download(column, label, path, name, mime):
    if path and os.path.exists(path):
        with open(path, "rb") as f:
            column.download_button(label, f.read(), name, mime, width="stretch")


def numbered(permissions, empty="_Nothing here._"):
    st.markdown("\n".join(f"{i}. {p}" for i, p in enumerate(permissions, 1)) if permissions else empty)


def count_rule_text(cfg):
    if cfg.PERMISSION_COUNT_MODE == "fixed":
        return f"exactly {cfg.PERMISSION_COUNT} per role"
    if cfg.PERMISSION_COUNT_MODE == "range":
        return f"{cfg.PERMISSION_COUNT_MIN} to {cfg.PERMISSION_COUNT_MAX} per role"
    if cfg.PERMISSION_COUNT_MODE == "per-role":
        return "a number per role" + (" from the ground truth" if cfg.uses_ground_truth_counts else "")
    return f"as many as needed, up to {cfg.PERMISSION_COUNT_MAX}"


def count_cell(cfg):
    """Number of permissions a role gets, as shown in the roles table for the modes without per-role numbers."""
    if cfg.PERMISSION_COUNT_MODE == "fixed":
        return str(cfg.PERMISSION_COUNT)
    if cfg.PERMISSION_COUNT_MODE == "range":
        return f"{cfg.PERMISSION_COUNT_MIN} to {cfg.PERMISSION_COUNT_MAX}"
    return f"model decides (up to {cfg.PERMISSION_COUNT_MAX})"


def method_name(label):
    return METHOD_LABELS.get(label, label)


def problems_only(status):
    """Log function for the pipelines: shows only problems, not the internal steps."""
    def log(message):
        message = str(message).strip()
        if message.startswith("!!"):
            status.write(f":orange[{message[2:].strip()}]")
    return log


# =============================================================================
# SIDEBAR: SETTINGS
# =============================================================================

def sidebar_settings(sample):
    """-> (config, llm) where llm = {"api_key": str or None, "ready": bool, "problem": str}."""
    cfg = Config()
    cfg.OUTPUT_DIR = session_dir()
    sb = st.sidebar
    sb.title("Settings")

    sb.subheader("Language model")
    cfg.LLM_PROVIDER = sb.radio(
        "Provider", list(PROVIDERS), format_func=PROVIDER_LABELS.get, horizontal=True,
        help="Ollama runs models on your own machine (not available on a hosted app). "
             "OpenAI and Gemini need an API key.")
    model, env_var = PROVIDERS[cfg.LLM_PROVIDER]
    cfg.LLM_MODEL_NAME = sb.text_input(
        "Model", model, key=f"model_{cfg.LLM_PROVIDER}",
        help={"ollama": "An Ollama model name; run `ollama pull <name>` first.",
              "openai": "An OpenAI chat model, e.g. gpt-4o-mini or gpt-4o.",
              "gemini": "A Gemini model, e.g. gemini-2.5-flash or gemini-2.5-pro."}[cfg.LLM_PROVIDER])
    llm = {"api_key": None, "ready": True, "problem": ""}
    if env_var:
        llm["api_key"] = configured_key(env_var)
        if llm["api_key"]:
            sb.caption(f"Using the {PROVIDER_LABELS[cfg.LLM_PROVIDER]} key configured for this app.")
        else:
            llm["api_key"] = sb.text_input(
                f"{PROVIDER_LABELS[cfg.LLM_PROVIDER]} API key", type="password", key=f"key_{cfg.LLM_PROVIDER}",
                help="Kept only for this browser session; never saved to disk.") or None
        if not llm["api_key"]:
            llm.update(ready=False, problem=f"Enter your {PROVIDER_LABELS[cfg.LLM_PROVIDER]} API key in the sidebar.")
    elif not ollama_running():
        llm.update(ready=False, problem="Ollama is not running. Start it with `ollama serve`, "
                                        "or choose OpenAI or Gemini in the sidebar.")
    if not llm["ready"]:
        sb.warning(llm["problem"])
    if env_var:
        sb.caption(f"Role descriptions and prompts are sent to {PROVIDER_LABELS[cfg.LLM_PROVIDER]}. "
                   "Use Ollama to keep everything on your machine.")

    cfg.PLATFORM_NAME = sb.text_input(
        "Platform (optional)", DEFAULTS.PLATFORM_NAME, key=f"platform_{sample}",
        placeholder="e.g. AWS IAM, Google Cloud IAM",
        help="Named in the prompt if given. Empty (default): the prompt names no platform or vendor.")

    sb.subheader("Prompting strategy")
    cfg.GENERATION_STRATEGY = sb.radio(
        "Strategy", list(STRATEGIES), index=list(STRATEGIES).index(DEFAULTS.GENERATION_STRATEGY),
        format_func=STRATEGY_LABELS.get, captions=[STRATEGY_HELP[k] for k in STRATEGIES],
        label_visibility="collapsed")

    sb.subheader("Permissions per role")
    cfg.PERMISSION_COUNT_MODE = sb.radio(
        "Count", list(COUNT_MODES), format_func=COUNT_LABELS.get, captions=[COUNT_HELP[k] for k in COUNT_MODES],
        label_visibility="collapsed")
    if cfg.PERMISSION_COUNT_MODE == "fixed":
        cfg.PERMISSION_COUNT = sb.number_input("Permissions per role", 1, 100, DEFAULTS.PERMISSION_COUNT)
    elif cfg.PERMISSION_COUNT_MODE == "range":
        c1, c2 = sb.columns(2)
        cfg.PERMISSION_COUNT_MIN = c1.number_input("Minimum", 1, 100, DEFAULTS.PERMISSION_COUNT_MIN)
        cfg.PERMISSION_COUNT_MAX = c2.number_input("Maximum", 1, 100, DEFAULTS.PERMISSION_COUNT_MAX)
    elif cfg.PERMISSION_COUNT_MODE == "per-role":
        cfg.PERMISSION_COUNT_MAX = sb.number_input("Maximum for roles without a number", 1, 100,
                                                   DEFAULTS.PERMISSION_COUNT_MAX)
        sb.caption("Set the numbers in the roles table of the generation pipeline.")
    else:
        cfg.PERMISSION_COUNT_MAX = sb.number_input("Maximum", 1, 100, DEFAULTS.PERMISSION_COUNT_MAX)

    with sb.expander("Advanced"):
        cfg.LLM_TEMPERATURE = st.slider("Temperature", 0.0, 1.0, DEFAULTS.LLM_TEMPERATURE, 0.05,
                                        help="Lower = more repeatable answers.")
        cfg.RAG_TOP_K = st.number_input("Reference entries per prompt (RAG)", 1, 50, DEFAULTS.RAG_TOP_K)
        cfg.FEW_SHOT_ROLES = st.number_input("Example roles per prompt (few-shot)", 1, 10, DEFAULTS.FEW_SHOT_ROLES)
        cfg.FEW_SHOT_PERMISSIONS = st.number_input("Permissions shown per example role", 1, 20,
                                                   DEFAULTS.FEW_SHOT_PERMISSIONS)
        cfg.RANDOM_SEED = st.number_input("Random seed (which examples are shown)", 0, 10_000, DEFAULTS.RANDOM_SEED)
        cfg.SBERT_MODEL_NAME = st.text_input("Similarity model", DEFAULTS.SBERT_MODEL_NAME,
                                             help="Sentence-embedding model that measures the closeness in meaning "
                                                  "of two texts. Used for search, merging wordings and validation.")
        cfg.DEDUPLICATION_THRESHOLD = st.slider(
            "Merge wordings above", 0.5, 1.0, DEFAULTS.DEDUPLICATION_THRESHOLD, 0.01,
            help="Generated permissions at least this similar in meaning get one shared wording.")
        cfg.REPORT_HIGHLIGHT_THRESHOLD = st.slider("Report: word highlight threshold", 0.0, 1.0,
                                                   DEFAULTS.REPORT_HIGHLIGHT_THRESHOLD, 0.05)
        st.markdown("**Knowledge base from your file**")
        cfg.KB_MODE = st.selectbox("PDF reading mode", ["auto", "permissions", "text"], help=(
            "permissions: only the permission entries of permission tables. "
            "text: any PDF, cut into overlapping sentence windows. auto: permissions if found, else text."))
        cfg.KB_PAGES = st.text_input("Pages", "", placeholder="All pages", help="e.g. 1-336 or 1-10,20-30.") or None
        cfg.KB_CHUNK_SIZE = st.number_input("Sentences per chunk (text mode)", 1, 20, DEFAULTS.KB_CHUNK_SIZE)
        cfg.KB_CHUNK_OVERLAP = min(DEFAULTS.KB_CHUNK_OVERLAP, cfg.KB_CHUNK_SIZE - 1)
    return cfg, llm


def use_knowledge_base(cfg, source, sample):
    """Points cfg at the knowledge base of `source`: the bundled one for the sample data, else one
    built in this session (rebuilt when the file or the reading options change)."""
    cfg.KB_SOURCE_FILE = source
    if not source:
        return
    if sample:
        cfg.KNOWLEDGE_BASE_CHUNKS, cfg.KNOWLEDGE_BASE_EMBEDDINGS = (DEFAULTS.KNOWLEDGE_BASE_CHUNKS,
                                                                    DEFAULTS.KNOWLEDGE_BASE_EMBEDDINGS)
        return
    kb_dir = os.path.join(session_dir(), "knowledge_base")
    cfg.KNOWLEDGE_BASE_CHUNKS = os.path.join(kb_dir, "knowledge_base_chunks.json")
    cfg.KNOWLEDGE_BASE_EMBEDDINGS = os.path.join(kb_dir, "knowledge_base_embeddings.npy")
    signature = (os.path.getsize(source), source, cfg.KB_MODE, cfg.KB_PAGES, cfg.KB_CHUNK_SIZE, cfg.SBERT_MODEL_NAME)
    if st.session_state.get("kb_signature") != signature:
        shutil.rmtree(kb_dir, ignore_errors=True)
        st.session_state["kb_signature"] = signature


def build_knowledge_base(cfg, log):
    knowledge_base_builder.build(cfg, get_sbert(cfg.SBERT_MODEL_NAME), log)


# =============================================================================
# 1. GENERATION PIPELINE
# =============================================================================

def generation_pipeline(cfg, llm, sample):
    """-> {role: description} of the roles file."""
    with st.container(border=True):
        st.subheader("1. Generation pipeline")
        st.caption("Writes the permissions of each role from its description. Never sees the real permissions.")

        files = st.columns(3, gap="medium")
        with files[0]:
            roles_file = input_file("Role descriptions (CSV)", "roles", DEFAULTS.ROLES_FILE, ("csv",),
                                    "Columns: role name, description, and optionally the number of permissions "
                                    "(a column named count).", sample)
        cfg.ROLES_FILE = roles_file
        roles = {}
        if roles_file:
            try:
                roles = cached_roles(roles_file, os.path.getmtime(roles_file))
            except Exception as e:
                st.error(f"Could not read the roles file: {e}")

        left, right = files[1], files[2]
        with left:
            if cfg.uses_examples:
                cfg.EXAMPLES_FILE = input_file(
                    "Example roles (CSV), for few-shot", "examples", DEFAULTS.EXAMPLES_FILE, ("csv",),
                    "Role and permission-description columns. A few roles are shown per prompt to set the style; "
                    "the role being generated is never shown.", sample)
            else:
                cfg.EXAMPLES_FILE = None
                st.text_input("Example roles", "Not used by this strategy", disabled=True, key="examples_off")
        with right:
            if cfg.uses_knowledge_base:
                source = input_file(
                    "Knowledge base source (PDF or CSV)", "kb", DEFAULTS.KB_SOURCE_FILE, ("pdf", "csv"),
                    "Permission documentation, used by RAG. Only the permission "
                    "entries are kept. Do not use the ground-truth file.", sample)
            else:
                source = None
                st.text_input("Knowledge base", "Not used by this strategy", disabled=True, key="kb_off")
            use_knowledge_base(cfg, source, sample)

        if len(roles) > 1:
            cfg.NUM_ROLES = st.slider("Number of roles to generate", 1, len(roles), min(DEFAULTS.NUM_ROLES, len(roles)),
                                      help="The first N roles of the file.")
        else:
            cfg.NUM_ROLES = len(roles)
        count_problems = roles_table(cfg, roles, sample) if roles else []

        missing = [name for name, needed, value in [
            ("role descriptions", True, roles),
            ("example roles", cfg.uses_examples, cfg.EXAMPLES_FILE),
            ("a knowledge base source", cfg.uses_knowledge_base, cfg.KB_SOURCE_FILE)] if needed and not value]
        missing += count_problems
        summary = (f"{STRATEGY_LABELS[cfg.GENERATION_STRATEGY]} · {PROVIDER_LABELS[cfg.LLM_PROVIDER]} "
                   f"`{cfg.LLM_MODEL_NAME}` · {count_rule_text(cfg)}")
        if missing:
            st.caption("Upload " + ", ".join(missing) + ".")
        elif not llm["ready"]:
            st.caption(llm["problem"])
        else:
            st.caption(summary)

        b1, b2, _ = st.columns([1, 2, 3])
        if b1.button("Preview prompt", disabled=bool(missing), width="stretch"):
            prompt_dialog(cfg, roles)
        start = b2.button("Run generation", type="primary", width="stretch",
                          disabled=bool(missing) or not llm["ready"])
        if start:
            run_generation_step(cfg, llm, roles)

        gen = st.session_state.get("generated")
        if gen:
            llm_map = gen["llm"]
            assignments = sum(map(len, llm_map.values()))
            m = st.columns(3)
            m[0].metric("Roles generated", len(llm_map))
            m[1].metric("Permissions per role", f"{assignments / max(len(llm_map), 1):.1f}")
            m[2].metric("Distinct permissions", len({p for perms in llm_map.values() for p in perms}))
    return roles


def roles_table(cfg, roles, sample):
    """The roles that will be generated, with the number of permissions of each. In "per-role" mode the
    numbers can be edited, starting from the roles file, the ground truth or empty. -> missing inputs."""
    selected = list(roles.items())[:cfg.NUM_ROLES or None]
    table = pd.DataFrame(selected, columns=["Role", "Description"])
    st.markdown("**Roles to generate**")
    if cfg.PERMISSION_COUNT_MODE != "per-role":
        table["Permissions"] = count_cell(cfg)
        st.dataframe(table, hide_index=True, width="stretch", height=min(38 + 35 * len(table), 250),
                     column_config={"Description": st.column_config.TextColumn(width="large")})
        return []

    file_counts = load_role_counts(cfg.ROLES_FILE)
    options = (["roles-file"] if file_counts else []) + ["ground-truth", "manual"]
    source = st.radio("Numbers per role", options, format_func=COUNT_SOURCE_LABELS.get, horizontal=True,
                      key=f"count_source_{bool(file_counts)}",
                      help="Source of the starting numbers. You can change any of them in the table.")
    cfg.PERMISSION_COUNT_SOURCE = source
    problems, prefill = [], {}
    if source == "roles-file":
        prefill = file_counts
    elif source == "ground-truth":
        gt_file = input_file("Ground truth (CSV), only the counts are read", "gt_counts", DEFAULTS.GROUND_TRUTH_FILE,
                             ("csv",), "Role and permission-description columns. Only the number of rows per role "
                                       "is used; the permissions themselves are not shown to the model.", sample)
        if gt_file:
            prefill = ground_truth_counts(gt_file)
        else:
            problems.append("the ground truth for the counts")
        st.caption(":orange[As in the original study: the model is told the number of real permissions of each role. "
                   "The results are then not fully independent of the ground truth; the settings file records this.]")
    if source != "manual" and prefill and not any(r in prefill for r, _ in selected):
        st.caption(":orange[None of these roles appears in that file. Check the role names.]")

    table["Permissions"] = pd.Series([prefill.get(r) for r, _ in selected], dtype="Int64")
    edited = st.data_editor(
        table, key=f"counts_{source}_{len(selected)}_{hash(tuple(sorted(prefill.items()))) % 10**8}",
        hide_index=True, width="stretch", height=min(38 + 35 * len(table), 250), disabled=["Role", "Description"],
        column_config={"Description": st.column_config.TextColumn(width="large"),
                       "Permissions": st.column_config.NumberColumn(
                           min_value=1, max_value=100, step=1,
                           help=f"Empty: the model decides, up to {cfg.PERMISSION_COUNT_MAX}.")})
    cfg.PERMISSION_COUNTS = {r: int(n) for r, n in zip(edited["Role"], edited["Permissions"]) if pd.notna(n)}
    st.caption(f"{len(cfg.PERMISSION_COUNTS)} of {len(selected)} roles have a number. "
               f"The others: the model decides, up to {cfg.PERMISSION_COUNT_MAX}.")
    return problems


@st.dialog("Prompt preview", width="large")
def prompt_dialog(cfg, roles):
    selected = list(roles)[:cfg.NUM_ROLES or None]
    role = st.selectbox("Role", selected)
    entries, _ = kb_info(cfg)
    if cfg.uses_knowledge_base and not entries:
        st.caption("The knowledge base is built on the first run; until then the preview leaves it out.")
    st.code(preview_prompt(cfg, roles, role, roles[role]), language=None, wrap_lines=True)


def preview_prompt(cfg, roles, role, description):
    """The prompt for one role with the current settings; does not contact the model."""
    from llm_generator import LLMGenerator
    preview = copy.copy(cfg)
    examples = load_role_permissions(cfg.EXAMPLES_FILE) if cfg.uses_examples and cfg.EXAMPLES_FILE else {}
    entries, embeddings = kb_info(cfg) if cfg.uses_knowledge_base else (None, None)
    sbert = get_sbert(cfg.SBERT_MODEL_NAME) if entries else None
    if cfg.uses_knowledge_base and not entries:
        preview.GENERATION_STRATEGY = "few-shot" if cfg.uses_examples else "zero-shot"
    generator = LLMGenerator(preview, sbert, examples=examples, role_descriptions=roles,
                             kb_entries=entries, kb_embeddings=embeddings, log=lambda *_: None,
                             counts=cfg.PERMISSION_COUNTS if cfg.PERMISSION_COUNT_MODE == "per-role" else None)
    return generator.build_prompt(role, description)


def run_generation_step(cfg, llm, roles):
    try:
        cfg.validate()
    except ValueError as e:
        st.error(str(e))
        return
    sbert = get_sbert(cfg.SBERT_MODEL_NAME)
    bar = st.progress(0.0, "Starting...")
    with st.status("Running the generation pipeline...", expanded=False) as status:
        def progress(i, n, role):
            bar.progress((i - 1) / n, f"Role {i} of {n}: {role}")
        try:
            llm_map = run_generation(cfg, sbert, roles, log=problems_only(status), progress=progress,
                                     api_key=llm["api_key"])
        except Exception as e:
            status.update(label="Generation failed", state="error")
            st.exception(e)
            return
        status.update(label="Generation finished", state="complete")
    bar.empty()
    if not llm_map:
        st.error(f"The model returned nothing. Check the model name `{cfg.LLM_MODEL_NAME}` and the log above "
                 "(for Ollama: `ollama list`; for OpenAI or Gemini: the API key and its quota).")
        return
    st.session_state["generated"] = {"cfg": cfg, "llm": llm_map, "roles": roles}
    st.session_state.pop("validated", None)
    st.session_state["toast"] = f"Generated {len(llm_map)} roles. See the Generated roles tab below."
    st.rerun()


# =============================================================================
# 2. VALIDATION PIPELINE
# =============================================================================

def validation_pipeline(cfg, sample):
    with st.container(border=True):
        st.subheader("2. Validation pipeline")
        st.caption("Optional. Compares the generated roles with real roles and scores their closeness in meaning.")

        inputs, roles_col, run_col = st.columns(3, gap="medium")
        with inputs:
            gt_file = input_file("Ground truth (CSV)", "gt", DEFAULTS.GROUND_TRUTH_FILE, ("csv",),
                                 "Role and permission-description columns. Role names must match the generated "
                                 "roles.", sample)
        gen = st.session_state.get("generated")
        uploaded_map = None
        with roles_col:
            if gen:
                labels = {"session": "From the generation pipeline", "upload": "Upload a role map"}
                source = st.radio("Roles to validate", list(labels), format_func=labels.get, horizontal=True)
            else:
                source = "upload"
            if source == "upload":
                up = st.file_uploader("Role map (JSON)", type="json", key="map_upload",
                                      help='{"role": ["permission", ...], ...}. Or run the generation pipeline first.')
                uploaded_map = save_upload(up, "role_map.json") if up else None
            else:
                st.caption(f"{len(gen['llm'])} roles from the language model.")

        with run_col:
            with_report = st.checkbox("Also write the PDF report (slower)", False)
            ready = gt_file and (uploaded_map or source == "session")
            if not ready:
                st.caption("Upload the ground truth" + ("" if gen or uploaded_map else
                                                        ", and run the generation or upload a role map") + ".")
            start = st.button("Run validation", type="primary", width="stretch", disabled=not ready)
        if start:
            run_validation_step(cfg, gt_file, uploaded_map if source == "upload" else None, with_report)

        state = st.session_state.get("validated")
        if state:
            cols = st.columns(len(state["results"]), gap="large")
            for col, (label, r) in zip(cols, state["results"].items()):
                s = r["summary_metrics"]
                col.markdown(f"**{method_name(label)}** · {s['roles_compared']} roles")
                m = col.columns(3)
                m[0].metric("Alignment", f"{s['avg_alignment_score']:.3f}")
                m[1].metric("Precision", f"{s['avg_precision']:.0%}")
                m[2].metric("Recall", f"{s['avg_recall']:.0%}")


def run_validation_step(cfg, gt_file, uploaded_map, with_report):
    gen = st.session_state.get("generated")
    run_cfg = copy.copy(gen["cfg"] if gen and not uploaded_map else cfg)
    run_cfg.GROUND_TRUTH_FILE = gt_file
    run_cfg.REPORT_HIGHLIGHT_THRESHOLD = cfg.REPORT_HIGHLIGHT_THRESHOLD
    sbert = get_sbert(run_cfg.SBERT_MODEL_NAME)
    with st.status("Running the validation pipeline...", expanded=False) as status:
        try:
            results = run_validation(run_cfg, sbert, uploaded_map, with_report, log=problems_only(status))
        except Exception as e:
            status.update(label="Validation failed", state="error")
            st.exception(e)
            return
        status.update(label="Validation finished", state="complete")
    if not results:
        st.error("No role name appears in both files. Check that the role names match.")
        return
    st.session_state["validated"] = {"cfg": run_cfg, "results": results}
    st.session_state["toast"] = "Validation finished. See the Validation results tab below."
    st.rerun()


# =============================================================================
# RESULT TABS
# =============================================================================

def tab_generated():
    gen = st.session_state.get("generated")
    if not gen:
        st.info("Run the generation pipeline to see the roles here.")
        return
    cfg, llm_map = gen["cfg"], gen["llm"]
    descriptions = gen.get("roles", {})
    st.caption(":material/info: Suggestions from a language model. Review every role before you use it.")

    nav, body = st.columns([1, 3], gap="large")
    with nav:
        query = st.text_input("Find a role", placeholder="Find a role")
        names = [r for r in llm_map if query.lower() in r.lower()]
        with st.container(height=420, border=False):
            role = st.radio("Role", names, label_visibility="collapsed") if names else None
    with body:
        if not role:
            st.caption("No role matches.")
        else:
            st.markdown(f"#### {role}")
            if descriptions.get(role):
                st.caption(descriptions[role])
            asked = (cfg.PERMISSION_COUNTS or {}).get(role) if cfg.PERMISSION_COUNT_MODE == "per-role" else None
            if asked:
                st.caption(f"Asked for {asked} permissions.")
            st.markdown(f"**Language model** ({cfg.LLM_MODEL_NAME}, {STRATEGY_LABELS[cfg.GENERATION_STRATEGY]})")
            numbered(llm_map.get(role, []), "_Nothing generated._")
            prompt_file = os.path.join(cfg.DRAFT_PERMISSIONS_DIR, f"{safe_filename(role)}.prompt.txt")
            if os.path.exists(prompt_file):
                with st.expander("Prompt sent to the model"):
                    st.code(open(prompt_file, encoding="utf-8").read(), language=None, wrap_lines=True)

    st.divider()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("**All permissions**, and the roles that use them")
        counts = Counter(p for perms in llm_map.values() for p in set(perms))
        st.dataframe(pd.DataFrame([{"Permission": p, "Roles": n,
                                    "Used by": ", ".join(r for r, perms in llm_map.items() if p in perms)}
                                   for p, n in counts.most_common()]),
                     hide_index=True, width="stretch", height=320)
    with right:
        st.markdown("**Permissions per role**")
        frame = pd.DataFrame({"Language model": pd.Series({r: len(p) for r, p in llm_map.items()})})
        st.dataframe(frame, width="stretch", height=320)

    c = st.columns(3)
    download(c[0], "Role map (JSON)", cfg.FINAL_ROLE_PERMISSION_MAP_FILE, "role_permission_map.json", "application/json")
    download(c[1], "All permissions (CSV)", cfg.CANONICAL_NAMESPACE_FILE, "permissions.csv", "text/csv")
    download(c[2], "Settings used (JSON)", cfg.GENERATION_SETTINGS_FILE, "generation_settings.json", "application/json")


def tab_validated():
    state = st.session_state.get("validated")
    if not state:
        st.info("Run the validation pipeline to see the results here.")
        return
    cfg, results = state["cfg"], state["results"]
    labels = list(results)

    rows = []
    for label in labels:
        s, a = results[label]["summary_metrics"], results[label]["advanced_metrics"]
        rows.append({"Method": method_name(label), "Roles": s["roles_compared"],
                     "Alignment": round(s["avg_alignment_score"], 4), "Precision": f"{s['avg_precision']:.1%}",
                     "Recall": f"{s['avg_recall']:.1%}", "Generated / role": round(s["avg_predicted_count"], 1),
                     "Real / role": round(s["avg_ground_truth_count"], 1),
                     "Keyword Jaccard": round(a["keyword_jaccard"], 4), "JS divergence": round(a["js_divergence"], 4)})
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("**Summary**")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with right:
        with st.expander("Meaning of the numbers"):
            st.markdown(METRICS_HELP)

    st.divider()
    nav, body = st.columns([1, 3], gap="large")
    with nav:
        label = st.selectbox("Method", labels, format_func=method_name)
        detailed = results[label]["detailed_results_by_role"]
        per_role = pd.DataFrame([{"Role": role, "Alignment": round(d["alignment_score"], 3)}
                                 for role, d in detailed.items()]).sort_values("Alignment", ascending=False)
        role = st.selectbox("Role", list(per_role["Role"]))
        st.dataframe(per_role, hide_index=True, width="stretch", height=300)
    with body:
        d = detailed[role]
        st.markdown(f"#### {role}")
        m = st.columns(4)
        m[0].metric("Alignment", f"{d['alignment_score']:.3f}")
        m[1].metric("Precision", f"{d['precision']:.0%}")
        m[2].metric("Recall", f"{d['recall']:.0%}")
        m[3].metric("Generated / real", f"{d['Predicted Count']} / {d['Ground Truth Count']}")
        pairs = pd.DataFrame(d["Matched Pairs"])
        if not pairs.empty:
            st.markdown("**Matched pairs**")
            pairs = pairs.rename(columns={"predicted": "Generated", "ground_truth": "Real", "similarity": "Similarity"})
            st.dataframe(pairs.sort_values("Similarity", ascending=False).round(3), hide_index=True, width="stretch")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("**Generated, no real partner**")
            numbered(d["Unmatched Predictions"], "_None._")
        with c2:
            st.markdown("**Real, not generated**")
            numbered(d["Unmatched Ground Truth"], "_None._")

    st.divider()
    c = st.columns(2 * len(labels))
    for i, label in enumerate(labels):
        results_file, report_file = cfg.VALIDATION_RESULTS_JSON, cfg.VALIDATION_REPORT_PDF
        download(c[2 * i], f"{method_name(label)}: results (JSON)", results_file,
                 os.path.basename(results_file), "application/json")
        download(c[2 * i + 1], f"{method_name(label)}: PDF report", report_file,
                 os.path.basename(report_file), "application/pdf")


def tab_knowledge_base(cfg):
    st.caption("The permission entries taken from your documentation: a name and a description each. "
               "RAG shows the model the entries closest to a role description.")
    if not cfg.KB_SOURCE_FILE:
        st.info("Choose a RAG strategy in the sidebar and add a knowledge base source in the generation pipeline.")
        return
    entries, embeddings = kb_info(cfg)
    if not entries:
        st.markdown(f"`{os.path.basename(cfg.KB_SOURCE_FILE)}` is not processed yet. It is processed on the first "
                    "generation run, or now:")
        if st.button("Build the knowledge base"):
            with st.status("Building the knowledge base...", expanded=True) as status:
                try:
                    build_knowledge_base(cfg, status.write)
                except Exception as e:
                    status.update(label="Build failed", state="error")
                    st.error(str(e))
                    return
                status.update(label="Knowledge base built", state="complete")
            st.rerun()
        return

    st.markdown(f"**{len(entries)} entries** from `{os.path.basename(cfg.KB_SOURCE_FILE)}`")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Search by meaning**")
        query = st.text_input("Describe a role or a task", placeholder="Describe a role or a task",
                              label_visibility="collapsed")
        if query:
            hits = top_k_entries(query, entries, embeddings, get_sbert(cfg.SBERT_MODEL_NAME), cfg.RAG_TOP_K)
            st.dataframe(pd.DataFrame([{"Similarity": round(s, 3), "Permission": e.get("name") or "",
                                        "Description": e["text"]} for e, s in hits]),
                         hide_index=True, width="stretch", height=380)
        else:
            st.caption(f"Shows the {cfg.RAG_TOP_K} closest entries, as RAG does for each role.")
    with right:
        st.markdown("**All entries**")
        query = st.text_input("Filter", placeholder="Filter by name or text", label_visibility="collapsed")
        table = pd.DataFrame(entries).rename(columns={"name": "Permission", "text": "Description"})
        if query:
            mask = table.apply(lambda col: col.astype(str).str.contains(query, case=False, regex=False)).any(axis=1)
            table = table[mask]
        st.dataframe(table, hide_index=True, width="stretch", height=380)


def method_overview():
    st.markdown("### Method")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### 1. Generation pipeline")
        st.markdown(GENERATION_STEPS)
        st.markdown("**Strategies**")
        st.markdown("\n".join(f"- **{STRATEGY_LABELS[k]}**: {STRATEGY_HELP[k]}" for k in STRATEGIES))
        st.markdown("**Permissions per role**")
        st.markdown("\n".join(f"- **{COUNT_LABELS[k]}**: {COUNT_HELP[k]}" for k in COUNT_MODES))
        st.markdown("*Per role* numbers can come from your roles file (a count column), from the ground truth "
                    "(only the number of permissions of each real role), or be typed in. Any of them can be edited "
                    "in the roles table.")
    with right:
        st.markdown("#### 2. Validation pipeline")
        st.markdown(VALIDATION_STEPS)
        st.markdown(METRICS_HELP)
    st.markdown("### Disclaimer")
    st.markdown(DISCLAIMER)


# =============================================================================
# PAGE
# =============================================================================

head, toggle = st.columns([4, 1], vertical_alignment="bottom")
head.title("RBAC role generator")
head.caption("Generates the permissions of roles from their descriptions with a language model, for any platform, "
             "and validates them against real roles.")
head.caption(f":material/info: {DISCLAIMER_SHORT} See the disclaimer at the bottom of the page.")
sample_data = toggle.toggle("Use the sample data", False, key="sample",
                            help="Azure roles and permissions and the Microsoft Graph permissions reference, "
                                 "bundled with the project. Off: upload your own files.")

config, llm_settings = sidebar_settings(sample_data)
if "toast" in st.session_state:
    st.toast(st.session_state.pop("toast"))

generation_pipeline(config, llm_settings, sample_data)
validation_pipeline(config, sample_data)

t1, t2, t3 = st.tabs(["Generated roles", "Validation results", "Knowledge base"])
with t1:
    tab_generated()
with t2:
    tab_validated()
with t3:
    tab_knowledge_base(config)

st.divider()
method_overview()
