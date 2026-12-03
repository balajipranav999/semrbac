# demo/

A Streamlit app that shows SemRBAC without an API key or a model download.

```bash
pip install -r demo/requirements.txt
streamlit run demo/app.py
```

| Tab | Purpose |
|---|---|
| 1. Review a role catalogue | Runs the role annotator on Azure, AWS or an uploaded CSV and lists the roles to review |
| 2. Mine roles | Semantic miner (standard and global), modified vs unmodified metric, compared with Azure's own roles, on the Azure user data |
| 3. Generated roles | Browses the saved RBAC Role Permission Generator runs in `data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/`: every PA scenario (strategy x count rule) on all 115 Azure roles |

To start in seconds, the demo uses a download-free vectoriser instead of Sentence-BERT. Its mining tab runs the semantic miner (`semrbac/miner/`) with the K and delta you choose. For the full setting with Sentence-BERT, run `python -m semrbac.miner --run modified_sbert`.

## Hosted demos

| App | Link |
|---|---|
| RBAC-NLP | <https://rbac-nlp.streamlit.app/> |
| RBAC Role Permission Generator | <https://rbacgenerator.streamlit.app/> |

## Hosting this demo

On Streamlit Community Cloud: new app -> this repository -> main file `demo/app.py`. It reads `demo/requirements.txt`.

The full generator UI (needs an LLM) is a separate app: `streamlit run semrbac/generator/app.py`.
