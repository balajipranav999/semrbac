#!/usr/bin/env bash
# =============================================================================
# reproduce_paper.sh - regenerate every number in the paper from this release.
#
#   bash scripts/reproduce_paper.sh            everything that runs without an LLM
#   bash scripts/reproduce_paper.sh --llm      also the LLM baselines and the generator
#                                              (needs Ollama with llama3.1:8b, and
#                                              OPENAI_API_KEY for the gpt-4o-mini runs)
#   bash scripts/reproduce_paper.sh --quick    TF-IDF only: checks the pipeline in about a minute
#
# Install first:  pip install -e ".[embeddings,dev]"   (--quick: ".[dev]"; --llm: ".[all]")
# Results go to outputs/ (miner/, baselines/, annotate/, generator/).
# On Windows, run it from Git Bash or WSL.
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."

# The miner iterates over Python sets, so its output depends on the
# string hash seed. Fix it so every run gives the same roles.
export PYTHONHASHSEED=0

MODE="${1:-}"
PY="${PYTHON:-python}"
step() { echo; echo "=== $* ==="; }

step "Data checksums"
"$PY" scripts/checksums.py --verify

step "Unit tests"
"$PY" -m pytest -q

if [[ "$MODE" == "--quick" ]]; then
    step "Quick check (TF-IDF, no downloads)"
    "$PY" -m semrbac.annotate  --config configs/annotate/quickstart_aws_tfidf.json
    "$PY" -m semrbac.miner     --config configs/miner/quickstart_tfidf.json
    "$PY" -m semrbac.baselines --config configs/baselines/quickstart_syntactic_tfidf.json \
                                        configs/baselines/quickstart_boolean_tfidf.json
    echo; echo "Quick check finished. Results in outputs/."
    exit 0
fi

step "Role-quality scores of the released catalogues (annotator)"
"$PY" -m semrbac.annotate --config configs/annotate/azure.json configs/annotate/aws.json

step "Semantic miner: modified vs unmodified metric, four embeddings"
"$PY" -m semrbac.miner --config \
    configs/miner/modified_sbert.json    configs/miner/unmodified_sbert.json \
    configs/miner/modified_glove.json    configs/miner/unmodified_glove.json \
    configs/miner/modified_fasttext.json configs/miner/unmodified_fasttext.json \
    configs/miner/modified_word2vec.json configs/miner/unmodified_word2vec.json

step "Semantic miner: no coverage target"
"$PY" -m semrbac.miner --config configs/miner/modified_sbert_no_delta.json

step "Baselines without an LLM: syntactic and Boolean"
"$PY" -m semrbac.baselines --config configs/baselines/syntactic.json configs/baselines/boolean.json

if [[ "$MODE" == "--llm" ]]; then
    step "LLM baselines (Ollama llama3.1:8b)"
    "$PY" -m semrbac.baselines --config configs/baselines/llm_llama3.1-8b.json configs/baselines/llm_upa_llama3.1-8b.json

    if [[ -n "${OPENAI_API_KEY:-}" ]]; then
        step "LLM baselines (OpenAI gpt-4o-mini)"
        "$PY" -m semrbac.baselines --config configs/baselines/llm_gpt-4o-mini.json configs/baselines/llm_upa_gpt-4o-mini.json
    else
        echo "OPENAI_API_KEY not set: skipping the gpt-4o-mini baselines."
    fi

    # The generator's settings are in semrbac/generator/config.py
    # (default: rag-few-shot, llama3.1:8b).
    step "Role generator: one run with the settings in semrbac/generator/config.py"
    "$PY" semrbac/generator/main.py

    step "Role generator: repeated runs per model (MODELS_TO_TEST in semrbac/generator/test.py)"
    "$PY" semrbac/generator/test.py
    "$PY" semrbac/generator/analyse_test_results.py
fi

echo; echo "Finished. Results in outputs/."
