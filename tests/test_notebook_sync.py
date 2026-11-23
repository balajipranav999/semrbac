"""The miner package and the notebooks must stay in sync.

Every function in semrbac/miner/{common,modified,modified_no_delta}.py,
semrbac/baselines/unmodified.py
and semrbac/miner/embeddings/{sbert,glove,fasttext,word2vec}.py is compared,
character for character, with the same function in the notebooks
(legacy/Semantic_RBAC_Project/notebooks). load_data() is the
notebooks' Phase 0 block as a function, so it is not compared.
"""

import ast
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PACKAGE = REPO / "semrbac"
NOTEBOOKS = REPO / "legacy" / "Semantic_RBAC_Project" / "notebooks"

SOURCES = {
    "miner/common.py": "ModifiedMetrics/MM_sbert.ipynb",
    "miner/modified.py": "ModifiedMetrics/MM_sbert.ipynb",
    "miner/modified_no_delta.py": "ModifiedMetrics/MM_sbert_experiments.ipynb",
    "baselines/unmodified.py": "UnmodifiedMetrics/UM_sbert.ipynb",
    "miner/embeddings/sbert.py": "ModifiedMetrics/MM_sbert.ipynb",
    "miner/embeddings/glove.py": "ModifiedMetrics/MM_glove.ipynb",
    "miner/embeddings/fasttext.py": "ModifiedMetrics/MM_fasttext.ipynb",
    "miner/embeddings/word2vec.py": "ModifiedMetrics/MM_word2vec.ipynb",
}


def functions(source: str) -> dict:
    lines = source.splitlines()
    return {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}


def notebook_functions(path: Path) -> dict:
    out = {}
    for cell in json.loads(path.read_text(encoding="utf-8"))["cells"]:
        if cell["cell_type"] == "code":
            out.update(functions("".join(cell["source"]).replace("!pip", "#pip")))
    return out


@pytest.mark.parametrize("module,notebook", SOURCES.items(), ids=list(SOURCES))
def test_functions_match_notebooks(module, notebook):
    mine = functions((PACKAGE / module).read_text(encoding="utf-8"))
    reference = notebook_functions(NOTEBOOKS / notebook)
    mine.pop("load_data", None)
    assert mine, module
    for name, text in mine.items():
        assert reference.get(name) == text, f"{module}:{name} differs from {notebook}"
