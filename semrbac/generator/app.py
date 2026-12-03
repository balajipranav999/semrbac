"""
================================================================================
app.py  -  web UI of the RBAC generator (PA and UA)

    streamlit run semrbac/generator/app.py

The page shows three steps, one below the other:

  Generation pipeline        PA, role-permission assignment: role descriptions
                             -> permissions, written by a language model.
                             Never reads the real permissions.
  Validation pipeline        compares the generated roles with a real
                             role-permission file.
  User assignment pipeline   UA, user-role assignment: gives users the generated
                             roles and builds their permissions (UPA = UA x PA);
                             compared with the Azure user-role assignment data.

Below them, tabs show the generated roles, the validation results, the user
assignments and the knowledge base. The method overview and the disclaimer are at the bottom of the page.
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
import io
import os
import shutil
import time
import urllib.request
import uuid
from collections import Counter

import pandas as pd
import streamlit as st

import knowledge_base_builder
from config import (COUNT_MODES, FEW_SHOT_SELECTIONS, OUTPUT_DIR, PROVIDERS, STRATEGIES, UA_CLUSTER_MODES,
                    UA_METHODS, Config)
from main import run_assignment, run_generation, run_validation
from utils_data import (knowledge_base_exists, load_knowledge_base, load_role_counts,
                        load_role_descriptions, load_role_map, load_role_permissions, safe_filename, top_k_entries)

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
COUNT_SOURCE_LABELS = {"roles-file": "From my roles file", "ground-truth": "From the ground-truth counts",
                       "manual": "Type them in"}
METHOD_LABELS = {"llm": "Language model"}
UA_METHOD_LABELS = {"cluster": "Role groups + random draw", "llm": "Language model", "random": "Random (baseline)"}
UA_METHOD_HELP = {"cluster": "Roles are grouped by meaning; each user draws roles guided by the groups.",
                  "llm": "The language model reads the roles and their permissions and assigns them.",
                  "random": "Roles drawn uniformly at random, ignoring their meaning. For comparison."}
UA_MODE_LABELS = {"spread": "Spread over groups", "cohesive": "Mostly one group"}
UA_MODE_HELP = {"spread": "Roles from different groups first, as in the original prototype.",
                "cohesive": "Roles from one group first, like one job area."}

st.set_page_config(page_title="RBAC generator: PA and UA", layout="wide")

DISCLAIMER_SHORT = ("Research prototype. Generated permissions are suggestions from a language model and can be "
                    "incomplete or wrong. Review them before you assign them to anyone.")

DISCLAIMER = """
- **Research prototype.** This tool supports research on role engineering. It is not a production access-control system.
- **Suggestions, not decisions.** The permissions are written by a language model. They can be incomplete, too broad, or simply wrong. A person who knows the platform must review every role before it is used, following least privilege.
- **Scores are not approval.** Validation measures the closeness of the wording to a reference set of roles. A high score does not mean that a role is safe or complete.
- **Your data.** With OpenAI or Gemini, role descriptions and the prompt are sent to that provider and its terms apply. With Ollama, everything stays on your machine. Uploaded files are kept only for your session.
- **Synthetic users.** The user assignments are made up, for testing role mining and analysis. They describe no real person or organisation.
- **No warranty.** The tool is provided as is. The bundled sample data is public documentation, used for demonstration only.
"""

GENERATION_STEPS = """
1. **Describe the roles.** Upload a CSV with a name and a short description for each role, and optionally its number of permissions.
2. **Choose the model input.** The strategy adds example roles, entries from your permission documentation, or both.
3. **Choose the number of permissions.** The model decides, a fixed number, a range, or a number per role.
4. **The model writes the permissions** of each role from its description.
5. **One wording per permission.** Permissions that mean the same thing get the same wording in every role.

The generation pipeline never sees the real permissions. Only *Per role, from the ground-truth counts* uses their number (a file with just a role and a count), as the original study did. The settings file records this.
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
| **Match F1** | F1 of the pairs whose similarity is at least the match threshold (0.7 by default). Penalises both missing and extra permissions. |
| **Precision** | Share of the generated permissions that found a real partner. |
| **Recall** | Share of the real permissions that were generated. |
| **Generated / real per role** | Average list lengths. Precision and recall mostly follow these. |
| **Keyword Jaccard** | Overlap of the vocabulary of generated and real permissions. Higher = closer. |
| **JS divergence** | Difference in word use. Lower = closer. |
"""

ASSIGNMENT_STEPS = """
1. **Role similarity.** Every permission is embedded; two roles are as similar as their permissions are on average.
2. **Role groups.** Similar roles form a group (the number is found automatically, or set by you).
3. **Users get roles.** Each synthetic user gets between the minimum and the maximum number of roles: drawn at random guided by the groups, or chosen by the language model. Optionally, every role goes to at least one user.
4. **Permissions of each user** (UPA): the union of the permissions of the user's roles.

The result is compared with the Azure user-role assignment data. The files use the format of the Azure data, so the role miner can run on them.
"""

COMPARISON_HELP = """
Only the roles found in both files are used. The UA matrices (users × roles, 1 = the user has the role) of the
first *N* users of both files are compared cell by cell, as in the original prototype, so the numbers depend on the
order of the users.

| Number | Meaning |
|---|---|
| **Jaccard** | Cells that are 1 in both, divided by cells that are 1 in either. Higher = closer. |
| **Cosine** | Cosine of the two matrices read as vectors. Higher = closer. |
"""



# What each uploaded file looks like: an explanation, a small example (shown as a table and offered as a
# template download). The rows are from the bundled Azure sample data.
FILE_FORMATS = {
    "roles": {
        "title": "Role descriptions (CSV)",
        "what": "The roles you want permissions for: **one row per role**, with its name and a one- or two-sentence "
                "description of what the role is for. This is the only file every strategy needs.",
        "columns": "- `role`: the role name (also accepted: `role name`, `role_name`).\n"
                   "- `description`: what a person in this role does.\n"
                   "- `count` (optional): how many permissions the role should get. Used only with the count "
                   "rule *Per role*; leave it out otherwise.",
        "tips": "Write the description in plain language, as in a job description. Unnamed columns: the first "
                "is read as the name, the second as the description.",
        "csv": "role,description,count\n"
               "Billing Administrator,Can perform common billing related tasks like updating payment information.,7\n"
               "Helpdesk Administrator,Can reset passwords for non-administrators and Helpdesk Administrators.,9\n"
               "Security Reader,Can read security information and reports in Microsoft Entra ID and Office 365.,32\n"
               "Printer Administrator,Can manage all aspects of printers and printer connectors.,1\n",
        "file": "example_role_descriptions.csv",
    },
    "examples": {
        "title": "Example roles (CSV), for few-shot",
        "what": "A few **finished roles with their permissions**, to show the model the style and level of detail "
                "you expect: **one row per role-permission pair**. Two or three roles are shown in each prompt; "
                "the role being generated is never shown.",
        "columns": "- `role`: the role name.\n"
                   "- `permission(action)` (optional): the permission identifier.\n"
                   "- `description`: what the permission allows. This is the text the model imitates.",
        "tips": "Use real roles of the same platform, ideally not the ones you generate. A handful of roles with "
                "3-10 permissions each is enough. No examples? Choose the *Zero-shot* or *RAG* strategy.",
        "csv": "role,permission(action),description\n"
               "Application Developer,microsoft.directory/applications/createAsOwner,"
               "\"Create all types of applications, and creator is added as the first owner\"\n"
               "Application Developer,microsoft.directory/oAuth2PermissionGrants/createAsOwner,"
               "\"Create OAuth 2.0 permission grants, with creator as the first owner\"\n"
               "Application Developer,microsoft.directory/servicePrincipals/createAsOwner,"
               "\"Create service principals, with creator as the first owner\"\n"
               "Attack Simulation Administrator,"
               "microsoft.office365.protectionCenter/attackSimulator/payload/allProperties/allTasks,"
               "Create and manage attack payloads in Attack Simulator\n"
               "Attack Simulation Administrator,"
               "microsoft.office365.protectionCenter/attackSimulator/reports/allProperties/read,"
               "\"Read reports of attack simulation, responses, and associated training\"\n",
        "file": "example_few_shot_roles.csv",
    },
    "kb": {
        "title": "Knowledge base source (CSV or PDF)",
        "what": "The **catalogue of permissions that exist on your platform**: one row per permission with its "
                "description, and **no roles**. For each role, RAG looks up the entries closest to the role "
                "description and puts them in the prompt, so the model writes permissions that really exist.",
        "columns": "CSV:\n"
                   "- `action` (or `name`, `permission`): the permission identifier.\n"
                   "- `description`: what it allows. Required; other columns are ignored.\n\n"
                   "PDF: permission documentation, e.g. the Microsoft Graph permissions reference. Permission "
                   "tables are read when found; otherwise the text is cut into passages.",
        "tips": "Do **not** upload the role-permission file (ground truth) here: it says which role holds which "
                "permission, so the results would no longer be independent of it.",
        "csv": "action,description\n"
               "microsoft.directory/applications/createAsOwner,"
               "\"Create all types of applications, and creator is added as the first owner\"\n"
               "microsoft.directory/users/password/update,Reset passwords for all users\n"
               "microsoft.directory/groups/create,Create Security groups and Microsoft 365 groups\n"
               "microsoft.azure.serviceHealth/allEntities/allTasks,Read and configure Azure Service Health\n"
               "microsoft.agentRegistry/allEntities/allProperties/read,"
               "Read all properties of Agent Registry in Microsoft Entra ID\n",
        "file": "example_knowledge_base.csv",
    },
    "gt": {
        "title": "Ground truth (CSV)",
        "what": "The **real permissions of the same roles**, to score the generated ones: one row per "
                "role-permission pair, in the same format as the example roles.",
        "columns": "- `role`: must match the generated role names exactly.\n"
                   "- `permission(action)` (optional): the permission identifier.\n"
                   "- `description`: what the permission allows; this text is compared.",
        "tips": "Roles that are not in both files are skipped.",
        "csv": "role,permission(action),description\n"
               "Desktop Analytics Administrator,microsoft.azure.serviceHealth/allEntities/allTasks,"
               "Read and configure Azure Service Health\n"
               "Desktop Analytics Administrator,microsoft.azure.supportTickets/allEntities/allTasks,"
               "Create and manage Azure support tickets\n"
               "Desktop Analytics Administrator,microsoft.directory/authorizationPolicy/standard/read,"
               "Read standard properties of authorization policy\n"
               "Desktop Analytics Administrator,microsoft.office365.desktopAnalytics/allEntities/allTasks,"
               "Manage all aspects of Desktop Analytics\n",
        "file": "example_ground_truth.csv",
    },
    "counts": {
        "title": "Permission counts (CSV)",
        "what": "**How many permissions each real role has**: one row per role with a number, and no "
                "permissions. The model is told to write exactly that many for the role.",
        "columns": "- `role`: must match the role names of the roles file.\n"
                   "- `count`: the number of permissions (also accepted: `permissions`, `permission_count`).",
        "tips": "Roles not in the file: the model decides. To make it from a ground-truth file, count its "
                "rows per role.",
        "csv": "role,count\n"
               "Billing Administrator,7\n"
               "Helpdesk Administrator,9\n"
               "Security Reader,32\n"
               "Printer Administrator,1\n",
        "file": "example_permission_counts.csv",
    },
    "ua_ref": {
        "title": "Real user assignments (CSV)",
        "what": "Which **users hold which roles** (for Azure: the Azure user-role assignment data): one row per "
                "user with the roles comma-separated. The generated users are compared with it.",
        "columns": "- `UserPrincipalName`: any user identifier (an anonymous number is enough).\n"
                   "- `DirectoryRoles`: the user's roles, comma-separated, in quotes if more than one.\n\n"
                   "Also accepted: one row per user-role pair (user, role), or a 0/1 matrix with one column per role.",
        "tips": "Role names must match the role map. Remove names and other personal data first.",
        "csv": "UserPrincipalName,DirectoryRoles\n"
               "1,Insights Analyst\n"
               "2,\"Security Reader, Knowledge Manager\"\n"
               "3,\"Exchange Administrator, Global Reader, Insights Analyst\"\n"
               "4,Intune Administrator\n",
        "file": "example_user_assignments.csv",
    },
    "map": {
        "title": "Role map (JSON)",
        "what": "Roles with their permissions, as written by the generation pipeline (*Role map (JSON)* download) "
                "or by any other method: **one key per role**, its value the list of permission descriptions.",
        "columns": "- key: the role name; must match the role names of the other file.\n"
                   "- value: a list of permission descriptions (text).",
        "tips": "Use the role map of an earlier run to validate it or to give its roles to users without "
                "generating again.",
        "json": '{\n'
                '  "Helpdesk Administrator": [\n'
                '    "Reset passwords for non-administrator users",\n'
                '    "Read standard properties of users"\n'
                '  ],\n'
                '  "Printer Administrator": [\n'
                '    "Create and manage printers and printer connectors"\n'
                '  ]\n'
                '}\n',
        "file": "example_role_map.json",
    },
}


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


def format_example(key, suffix=""):
    """Example-file button under an upload field: what the file contains, its columns, a preview
    and a template to download."""
    fmt = FILE_FORMATS[key]
    with st.popover("Example file", icon=":material/description:", width="stretch"):
        st.markdown(f"**{fmt['title']}**")
        st.markdown(fmt["what"])
        st.markdown(("**Format**\n\n" if "json" in fmt else "**Columns**\n\n") + fmt["columns"])
        if "json" in fmt:
            st.code(fmt["json"], language="json")
            data, mime = fmt["json"], "application/json"
        else:
            st.dataframe(pd.read_csv(io.StringIO(fmt["csv"])), hide_index=True, width="stretch")
            data, mime = fmt["csv"], "text/csv"
        st.caption(fmt["tips"])
        st.download_button("Download this example", data.encode("utf-8"), fmt["file"], mime,
                           key=f"{key}{suffix}_example_download", icon=":material/download:", width="stretch")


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
    """Log function for the three steps: shows only problems, not the internal steps."""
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
    providers = list(PROVIDERS)
    # Hosted app (no Ollama): start with the first provider whose API key is in the app secrets.
    default = 0
    if not ollama_running():
        default = next((i for i, p in enumerate(providers) if PROVIDERS[p][1] and configured_key(PROVIDERS[p][1])), 0)
    cfg.LLM_PROVIDER = sb.radio(
        "Provider", providers, index=default, format_func=PROVIDER_LABELS.get, horizontal=True,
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
        cfg.FEW_SHOT_SELECTION = st.selectbox(
            "How example roles are chosen (few-shot)", list(FEW_SHOT_SELECTIONS),
            index=list(FEW_SHOT_SELECTIONS).index(DEFAULTS.FEW_SHOT_SELECTION),
            format_func=lambda s: {"random": "At random", "random-unseeded": "At random, no seed",
                                   "similar": "Most similar description"}[s],
            help="At random: drawn with the random seed below. At random, no seed: different examples on "
                 "every run. Most similar description: the roles whose descriptions are closest in meaning "
                 "to the role being generated.")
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
# GENERATION PIPELINE (PA, role-permission assignment)
# =============================================================================

def generation_pipeline(cfg, llm, sample):
    """-> {role: description} of the roles file."""
    with st.container(border=True):
        st.subheader("Generation pipeline")
        st.caption("Writes the permissions of each role from its description. Never sees the real permissions.")

        files = st.columns(3, gap="medium")
        with files[0]:
            roles_file = input_file("Role descriptions (CSV)", "roles", DEFAULTS.ROLES_FILE, ("csv",),
                                    "Columns: role name, description, and optionally the number of permissions "
                                    "(a column named count).", sample)
            format_example("roles")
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
                format_example("examples")
            else:
                cfg.EXAMPLES_FILE = None
                st.text_input("Example roles", "Not used by this strategy", disabled=True, key="examples_off")
        with right:
            if cfg.uses_knowledge_base:
                source = input_file(
                    "Knowledge base source (PDF or CSV)", "kb", DEFAULTS.KB_SOURCE_FILE, ("pdf", "csv"),
                    "Permission documentation, used by RAG. Only the permission "
                    "entries are kept. Do not use the ground-truth file.", sample)
                format_example("kb")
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
        counts_file_default = getattr(
            DEFAULTS, "COUNTS_FILE",
            os.path.join(os.path.dirname(DEFAULTS.GROUND_TRUTH_FILE), "Azure_Role_Permission_Counts.csv"))
        if not hasattr(DEFAULTS, "COUNTS_FILE"):
            st.warning("The running configuration is missing `COUNTS_FILE`; using the bundled permission-counts "
                       "path. Redeploy the latest app code if this keeps happening.")
        counts_file = input_file("Permission counts (CSV): role, count", "gt_counts", counts_file_default,
                                 ("csv",), "One row per role with its number of real permissions. The file has "
                                           "no permissions, only the numbers.", sample)
        format_example("counts")
        if counts_file:
            cfg.COUNTS_FILE = counts_file
            prefill = load_role_counts(counts_file)
            if not prefill:
                st.caption(":orange[No count column found. The file needs a `role` and a `count` column.]")
        else:
            problems.append("the permission counts file")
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
    st.session_state.pop("assigned", None)
    st.session_state["toast"] = f"Generated {len(llm_map)} roles. See the Generated roles tab below."
    st.rerun()


# =============================================================================
# VALIDATION PIPELINE
# =============================================================================

def validation_pipeline(cfg, sample):
    with st.container(border=True):
        st.subheader("Validation pipeline")
        st.caption("Compares the generated roles with real roles and scores their closeness in meaning.")

        inputs, roles_col, run_col = st.columns(3, gap="medium")
        with inputs:
            gt_file = input_file("Ground truth (CSV)", "gt", DEFAULTS.GROUND_TRUTH_FILE, ("csv",),
                                 "Role and permission-description columns. Role names must match the generated "
                                 "roles.", sample)
            format_example("gt")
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
                format_example("map", "_validation")
                uploaded_map = save_upload(up, "role_map.json") if up else None
            else:
                st.caption(f"{len(gen['llm'])} roles from the language model.")

        with run_col:
            with_report = st.checkbox("Also write the PDF report (slower)", False)
            ready = gt_file and (uploaded_map or source == "session")
            if not ready:
                st.caption("Upload the ground truth" + ("" if gen or uploaded_map else
                                                        ", and run the generation pipeline or upload a role map") + ".")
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
# USER ASSIGNMENT PIPELINE (UA, user-role assignment)
# =============================================================================

def assignment_pipeline(cfg, llm, sample):
    with st.container(border=True):
        st.subheader("User assignment pipeline")
        st.caption("Gives users roles from the role map (UA) and builds the permissions each user holds (UPA). "
                   "The result is compared with the Azure user-role assignment data.")

        roles_col, method_col, run_col = st.columns(3, gap="medium")
        gen = st.session_state.get("generated")
        uploaded_map = None
        with roles_col:
            if gen:
                labels = {"session": "From the generation pipeline", "upload": "Upload a role map"}
                source = st.radio("Roles to assign", list(labels), format_func=labels.get, horizontal=True,
                                  key="ua_source")
            else:
                source = "upload"
            if source == "upload":
                up = st.file_uploader("Role map (JSON)", type="json", key="ua_map_upload",
                                      help='{"role": ["permission", ...], ...}. Or run the generation pipeline first.')
                format_example("map", "_ua")
                uploaded_map = save_upload(up, "ua_role_map.json") if up else None
            else:
                st.caption(f"{len(gen['llm'])} roles from the language model.")
            cfg.NUM_USERS = st.number_input("Users", 1, 5000, DEFAULTS.NUM_USERS, key="ua_users",
                                            help="Number of synthetic users (User_1, User_2, ...). Default: 671, "
                                                 "as many as the Azure users who hold a role.")
            c1, c2 = st.columns(2)
            cfg.MIN_ROLES_PER_USER = c1.number_input("Min roles per user", 0, 50, DEFAULTS.MIN_ROLES_PER_USER,
                                                     key="ua_min")
            cfg.MAX_ROLES_PER_USER = c2.number_input("Max roles per user", 1, 50, DEFAULTS.MAX_ROLES_PER_USER,
                                                     key="ua_max")
        with method_col:
            cfg.UA_METHOD = st.radio("Method", list(UA_METHODS), format_func=UA_METHOD_LABELS.get,
                                     captions=[UA_METHOD_HELP[k] for k in UA_METHODS], key="ua_method")
            if cfg.UA_METHOD == "cluster":
                cfg.UA_CLUSTER_MODE = st.radio("Roles of one user", list(UA_CLUSTER_MODES),
                                               format_func=UA_MODE_LABELS.get,
                                               captions=[UA_MODE_HELP[k] for k in UA_CLUSTER_MODES], key="ua_mode")
                cfg.UA_NUM_CLUSTERS = st.number_input("Role groups (0 = automatic)", 0, 200,
                                                      DEFAULTS.UA_NUM_CLUSTERS, key="ua_groups",
                                                      help="0: Affinity Propagation finds the number of groups.")
            else:
                cfg.UA_LLM_BATCH_SIZE = st.number_input("Users per prompt", 1, 200, DEFAULTS.UA_LLM_BATCH_SIZE,
                                                        key="ua_batch")
                cfg.UA_PROMPT_PERMISSIONS = st.number_input("Permissions shown per role (0 = all)", 0, 100,
                                                            DEFAULTS.UA_PROMPT_PERMISSIONS, key="ua_shown")
            cfg.UA_COVER_ALL_ROLES = st.checkbox("Every role to at least one user", DEFAULTS.UA_COVER_ALL_ROLES,
                                                 key="ua_cover")
        with run_col:
            compare = st.checkbox("Compare with user-role assignments", sample, key=f"ua_compare_{sample}",
                                  help="For Azure: the Azure user-role assignment data.")
            ref_file = input_file("User-role assignments (CSV)", "ua_ref", DEFAULTS.UA_REFERENCE_FILE, ("csv",),
                                  "One row per user with the roles comma-separated (user, roles), one row per "
                                  "user-role pair, or a 0/1 matrix. Role names must match the role map.",
                                  sample) if compare else None
            problems = []
            if not (uploaded_map or source == "session"):
                problems.append("a role map (run the generation pipeline or upload one)")
            if cfg.MIN_ROLES_PER_USER > cfg.MAX_ROLES_PER_USER:
                problems.append("a minimum no larger than the maximum")
            if compare and not ref_file:
                problems.append("the real user assignments")
            needs_llm = cfg.UA_METHOD == "llm"
            if problems:
                st.caption("Needs " + ", ".join(problems) + ".")
            elif needs_llm and not llm["ready"]:
                st.caption(llm["problem"])
            start = st.button("Run user assignment", type="primary", width="stretch",
                              disabled=bool(problems) or (needs_llm and not llm["ready"]))
        if start:
            run_assignment_step(cfg, llm, gen["llm"] if source == "session" else None, uploaded_map, ref_file)

        state = st.session_state.get("assigned")
        if state:
            s = state["result"]["stats"]
            m = st.columns(4)
            m[0].metric("Users", s["users"])
            m[1].metric("Roles per user", f"{s['avg_roles_per_user']:.2f}")
            m[2].metric("Users per role", f"{s['avg_users_per_role']:.1f}")
            m[3].metric("Roles without users", len(s["roles_without_users"]))


def run_assignment_step(cfg, llm, role_map, uploaded_map, reference_file):
    try:
        cfg.validate_assignment()
        role_map = role_map if role_map is not None else load_role_map(uploaded_map)
    except Exception as e:
        st.error(str(e))
        return
    run_cfg = copy.copy(cfg)
    sbert = get_sbert(run_cfg.SBERT_MODEL_NAME)
    bar = st.progress(0.0, "Starting...") if run_cfg.UA_METHOD == "llm" else None
    with st.status("Running the user assignment pipeline...", expanded=False) as status:
        def progress(i, n, text):
            if bar:
                bar.progress((i - 1) / n, f"Prompt {i} of {n}: {text}")
        try:
            result = run_assignment(run_cfg, sbert, role_map=role_map, reference_file=reference_file,
                                    log=problems_only(status), progress=progress, api_key=llm["api_key"])
        except Exception as e:
            status.update(label="User assignment failed", state="error")
            st.exception(e)
            return
        status.update(label="User assignment finished", state="complete")
    if bar:
        bar.empty()
    st.session_state["assigned"] = {"cfg": run_cfg, "result": result, "role_map": role_map}
    st.session_state["toast"] = (f"Assigned roles to {result['stats']['users']} users. "
                                 "See the User assignments tab below.")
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
                     "Alignment": round(s["avg_alignment_score"], 4), "Match F1": round(s["avg_match_f1"], 4),
                     "Precision": f"{s['avg_precision']:.1%}",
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


def tab_assigned():
    state = st.session_state.get("assigned")
    if not state:
        st.info("Run the user assignment pipeline to see the users here.")
        return
    cfg, result, role_map = state["cfg"], state["result"], state["role_map"]
    assignments, stats = result["assignments"], result["stats"]
    method = UA_METHOD_LABELS[cfg.UA_METHOD]
    if cfg.UA_METHOD == "cluster":
        method += f", {UA_MODE_LABELS[cfg.UA_CLUSTER_MODE].lower()}"
    elif cfg.UA_METHOD == "llm":
        method += f" ({cfg.LLM_MODEL_NAME})"
    st.caption(":material/info: Synthetic users, made up for testing and research.")
    st.markdown(f"**{stats['users']} users, {stats['roles']} roles** · {method} · "
                f"{cfg.MIN_ROLES_PER_USER} to {cfg.MAX_ROLES_PER_USER} roles per user · "
                f"{len(set(result['clusters'].values()))} role groups")
    fixes = {k: v for k, v in (result["repairs"] or {}).items() if v}
    if fixes:
        st.caption(":orange[Fixed in the model's answer: " + ", ".join(f"{k.replace('_', ' ')} {v}"
                                                                       for k, v in fixes.items()) + ".]")
    if result["uncovered_roles"]:
        st.caption(f":orange[{len(result['uncovered_roles'])} roles have no user: "
                   + ", ".join(result["uncovered_roles"][:10]) + ("..." if len(result["uncovered_roles"]) > 10 else "")
                   + ". Add users or raise the maximum roles per user.]")

    nav, body = st.columns([1, 3], gap="large")
    with nav:
        query = st.text_input("Find a user or role", placeholder="Find a user or role", key="ua_find").lower()
        users = [u for u, rs in assignments.items() if query in u.lower() or any(query in r.lower() for r in rs)]
        if len(users) > 500:
            st.caption(f"First 500 of {len(users)} users.")
        with st.container(height=420, border=False):
            user = st.radio("User", users[:500], label_visibility="collapsed", key="ua_user") if users else None
    with body:
        if not user:
            st.caption("No user matches.")
        else:
            held = assignments[user]
            st.markdown(f"#### {user}")
            st.markdown(f"**Roles** ({len(held)})")
            numbered(held, "_No role._")
            perms = list(dict.fromkeys(p for r in held for p in role_map.get(r, [])))
            st.markdown(f"**Permissions** ({len(perms)}, the union of the permissions of these roles)")
            with st.container(height=260, border=False):
                numbered(perms, "_None._")

    st.divider()
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Users per role**")
        st.bar_chart(pd.Series(stats["users_per_role"], name="Users"), height=320)
    with right:
        st.markdown("**Roles per user**")
        sizes = Counter(len(rs) for rs in assignments.values())
        st.bar_chart(pd.Series({str(k): sizes[k] for k in sorted(sizes)}, name="Users"), height=320)

    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("**Role groups** (by similarity in meaning)")
        groups = {}
        for role, group in result["clusters"].items():
            groups.setdefault(group, []).append(role)
        st.dataframe(pd.DataFrame([{"Group": g + 1, "Roles": len(rs), "Members": ", ".join(rs)}
                                   for g, rs in sorted(groups.items())]),
                     hide_index=True, width="stretch", height=320)
    with right:
        st.markdown("**Role similarity** (mean similarity of the two roles' permissions)")
        similarity = result["similarity"].round(2)
        try:
            st.dataframe(similarity.style.background_gradient(cmap="YlGnBu", axis=None).format("{:.2f}"),
                         width="stretch", height=320)
        except ImportError:                          # the colour scale needs matplotlib
            st.dataframe(similarity, width="stretch", height=320)

    comparison = result.get("comparison")
    if comparison:
        st.divider()
        st.markdown("**Compared with the real user assignments**")
        if not comparison.get("shared_roles"):
            st.warning(comparison.get("note", "No role in common."))
        else:
            fmt = lambda v: "n/a" if v is None else f"{v:.3f}"     # noqa: E731
            m = st.columns(2)
            m[0].metric("Jaccard", fmt(comparison["jaccard"]))
            m[1].metric("Cosine", fmt(comparison["cosine"]))
            st.caption(f"{comparison['shared_roles']} of {comparison['generated_roles']} roles appear in the real "
                       f"file. The UA matrices of the first {comparison['users_compared']} users are compared "
                       "cell by cell, as in the original prototype, so the numbers depend on the order of the users.")

    st.divider()
    c = st.columns(3)
    download(c[0], "User assignments (CSV)", cfg.USER_ASSIGNMENT_FILE, "user_assignment.csv", "text/csv")
    download(c[1], "UA matrix (CSV)", cfg.UA_MATRIX_FILE, "ua_matrix.csv", "text/csv")
    download(c[2], "UPA matrix (CSV)", cfg.UPA_FILE, "user_permission_assignment.csv", "text/csv")
    c = st.columns(3)
    download(c[0], "Role permissions (CSV)", cfg.PERMISSION_ASSIGNMENT_FILE, "permission_assignment.csv", "text/csv")
    download(c[1], "Role similarity (CSV)", cfg.ROLE_SIMILARITY_FILE, "role_similarity.csv", "text/csv")
    download(c[2], "Summary (JSON)", cfg.ASSIGNMENT_SUMMARY_FILE, "assignment_summary.json", "application/json")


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
        st.markdown("#### Generation pipeline (PA: role → permissions)")
        st.markdown(GENERATION_STEPS)
        st.markdown("**Strategies**")
        st.markdown("\n".join(f"- **{STRATEGY_LABELS[k]}**: {STRATEGY_HELP[k]}" for k in STRATEGIES))
        st.markdown("**Permissions per role**")
        st.markdown("\n".join(f"- **{COUNT_LABELS[k]}**: {COUNT_HELP[k]}" for k in COUNT_MODES))
        st.markdown("*Per role* numbers can come from your roles file (a count column), from a counts file "
                    "(role and number of permissions of each real role, no permissions), or be typed in. Any of "
                    "them can be edited in the roles table.")
    with right:
        st.markdown("#### Validation pipeline")
        st.markdown(VALIDATION_STEPS)
        st.markdown(METRICS_HELP)
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### User assignment pipeline (UA: users → roles)")
        st.markdown(ASSIGNMENT_STEPS)
        st.markdown("**Methods**")
        st.markdown("\n".join(f"- **{UA_METHOD_LABELS[k]}**: {UA_METHOD_HELP[k]}" for k in UA_METHODS))
        st.markdown("\n".join(f"- **{UA_MODE_LABELS[k]}**: {UA_MODE_HELP[k]}" for k in UA_CLUSTER_MODES))
    with right:
        st.markdown("#### Comparison with real user assignments")
        st.markdown(COMPARISON_HELP)
    st.markdown("### Disclaimer")
    st.markdown(DISCLAIMER)



# =============================================================================
# PAGE
# =============================================================================

head, toggle = st.columns([4, 1], vertical_alignment="bottom")
head.title("RBAC generator: PA and UA")
head.caption("Generation pipeline: writes the permissions of roles from their descriptions with a language model, "
             "for any platform. Validation pipeline: compares them with real roles. User assignment pipeline: "
             "assigns the roles to synthetic users.")
head.caption(f":material/info: {DISCLAIMER_SHORT} See the disclaimer at the bottom of the page.")
sample_data = toggle.toggle("Use the sample data", False, key="sample",
                            help="Azure roles and permissions and the Microsoft Graph permissions reference, "
                                 "bundled with the project. Off: upload your own files.")

config, llm_settings = sidebar_settings(sample_data)
if "toast" in st.session_state:
    st.toast(st.session_state.pop("toast"))

generation_pipeline(config, llm_settings, sample_data)
validation_pipeline(config, sample_data)
assignment_pipeline(config, llm_settings, sample_data)

t1, t2, t3, t4 = st.tabs(["Generated roles", "Validation results", "User assignments", "Knowledge base"])
with t1:
    tab_generated()
with t2:
    tab_validated()
with t3:
    tab_assigned()
with t4:
    tab_knowledge_base(config)

st.divider()
method_overview()
