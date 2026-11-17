# Third-party material and terms

SemRBAC builds on the sources and models below. Their own terms continue to
apply to the material taken from them.

| Source | Used for | Where in this repo | Terms |
|---|---|---|---|
| Microsoft Learn: Microsoft Entra built-in roles | Role names, permission (action) names and descriptions | `data/azure/Azure_Permission_Assignment.csv`, `data/azure/Azure_Roles_Description.csv` | Microsoft Learn documentation terms (MicrosoftDocs content is published under CC BY 4.0) |
| Microsoft Graph API documentation (PDF) | RAG retrieval source for the generator | `data/azure/knowledge_base/graph-api.pdf` and the derived `knowledge_base_chunks.json` / `knowledge_base_embeddings.npy` | Microsoft Graph documentation terms (CC BY 4.0 for docs, MIT for code samples) |
| Azure user-role assignments | User-role table used for role mining | `data/azure/Azure_User_Assignment.csv` | Released with SemRBAC under CC BY 4.0; see the Azure datasheet |
| AWS documentation: Managed Policy Reference and Service Authorization Reference | Policy names, IAM action names and descriptions, policy descriptions | `data/aws/AWS_Permission_Assignment.csv`, `data/aws/AWS_Role_Descriptions.csv` | AWS documentation terms (AWS Site Terms; parts of the docs are published under CC BY-SA 4.0) |
| Meta Llama 3 / 3.1 | Drafting permissions (`llama3.1:8b` via Ollama) | `data/synthetic/` drafts | Llama 3 / 3.1 Community License |
| OpenAI models (e.g. gpt-4o-mini) | LLM baselines / optional generator backend | used at run time | OpenAI Terms of Use |
| Google Gemini | Optional generator backend | used at run time | Google Gemini API Terms |
| sentence-transformers `all-MiniLM-L6-v2` | SBERT embeddings | downloaded at run time | Apache-2.0 |
| GloVe (`glove-wiki-gigaword-100`) | Embedding comparison | downloaded at run time via gensim | ODC-PDDL |
| FastText (`fasttext-wiki-news-subwords-300`) | Embedding comparison | downloaded at run time via gensim | CC BY-SA 3.0 |
| Word2Vec (`word2vec-google-news-300`) | Embedding comparison | downloaded at run time via gensim | Apache-2.0 |
