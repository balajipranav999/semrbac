# demo/

A Streamlit app that shows SemRBAC without an API key or a model download.

```bash
pip install -r demo/requirements.txt
streamlit run demo/app.py
```

| Tab | What it does |
|---|---|
| 1. Score a role catalogue | Runs the annotator on Azure, AWS or an uploaded CSV and lists the roles to review |
| 2. Mine roles | Semantic miner (standard and global) vs the syntactic and Boolean baselines on the Azure user data |
| 3. Generated roles | Browses the saved LLM generator run in `data/synthetic/` |

To start in seconds, the demo uses a download-free vectoriser instead of Sentence-BERT. Its mining tab runs the semantic miner (`semrbac/miner/`) with the K and delta you choose. For the paper's setting, run `python -m semrbac.miner --config configs/miner/modified_sbert.json`.

## Hosted demos

| App | Link |
|---|---|
| RBAC-NLP | <https://rbac-nlp.streamlit.app/> |
| Role generator | <https://rbacgenerator.streamlit.app/> |

## Hosting this demo

On Streamlit Community Cloud: new app -> this repository -> main file `demo/app.py`. It reads `demo/requirements.txt`.

The full generator UI (needs an LLM) is a separate app: `streamlit run semrbac/generator/app.py`.
