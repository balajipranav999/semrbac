# Third-party material and terms

SemRBAC builds on the sources and models below. Their own terms continue to
apply to the material taken from them.

| Source | Used for | Location in this repo | Terms |
|---|---|---|---|
| Microsoft Learn: Microsoft Entra built-in roles | Role names, permission (action) names and descriptions | `data/azure/Azure_Permission_Assignment.csv`, `data/azure/Azure_Roles_Description.csv` | Microsoft Learn documentation terms (MicrosoftDocs content is published under CC BY 4.0) |
| Microsoft Graph API: Entra resource actions (`resourceNamespaces/{ns}/resourceActions`) | Default RAG knowledge base for the generator | `data/azure/knowledge_base/entra_resource_actions.csv` and the derived `entra_actions_chunks.json` / `entra_actions_embeddings.npy` | Microsoft APIs Terms of Use; the action names and descriptions are the same as those published on Microsoft Learn (CC BY 4.0) |
| Microsoft Graph API documentation (PDF) | RAG retrieval source for the generator | `data/azure/knowledge_base/graph-api.pdf` and the derived `knowledge_base_chunks.json` / `knowledge_base_embeddings.npy` | Microsoft Graph documentation terms (CC BY 4.0 for docs, MIT for code samples) |
| Azure user-role assignments | User-role table used for role mining | `data/azure/Azure_User_Assignment.csv` | Not in the public repository; shared with researchers on request (see `data/azure/Azure_User_Assignment.README.md`) |
| AWS documentation: Managed Policy Reference and Service Authorization Reference | Policy names, IAM action names and descriptions, policy descriptions | `data/aws/AWS_Permission_Assignment.csv`, `data/aws/AWS_Role_Descriptions.csv` | AWS documentation terms (AWS Site Terms; parts of the docs are published under CC BY-SA 4.0) |
| Meta Llama 3 / 3.1 | Drafting permissions (`llama3.1:8b` via Ollama) | `data/synthetic/` drafts | Llama 3 / 3.1 Community License |
| OpenAI models (e.g. gpt-4o-mini) | Optional generator backend | used at run time | OpenAI Terms of Use |
| Google Gemini | Optional generator backend | used at run time | Google Gemini API Terms |
| sentence-transformers `all-MiniLM-L6-v2` | SBERT embeddings | downloaded at run time | Apache-2.0 |
| GloVe (`glove-wiki-gigaword-100`) | Embedding comparison | downloaded at run time via gensim | ODC-PDDL |
| FastText (`fasttext-wiki-news-subwords-300`) | Embedding comparison | downloaded at run time via gensim | CC BY-SA 3.0 |
| Word2Vec (`word2vec-google-news-300`) | Embedding comparison | downloaded at run time via gensim | Apache-2.0 |
