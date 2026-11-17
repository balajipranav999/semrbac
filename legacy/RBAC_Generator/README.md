# Azure RBAC Role Generation & Validation Framework

A production-grade Python framework designed to use Large Language Models (LLMs) to generate, standardize, and validate Microsoft Azure RBAC permissions.

This system solves the "stateless/random" nature of LLM outputs by implementing a **Namespace Standardization Pipeline** that clusters semantic permissions into a canonical dictionary before validating them against Ground Truth data using the Hungarian Algorithm.

## 🏗️ Architecture

The system is modular and class-based, consisting of two primary pipelines and a reporting engine.

### Core Components

* **`NamespacePipeline` (The Builder):** Generates draft permissions, performs semantic clustering (SBERT), and builds a de-duplicated "Canonical Namespace" (Global Dictionary).
* **`ValidationPipeline` (The Tester):** Standardizes role outputs against the namespace and validates them against Ground Truth using 1-to-1 optimal matching (Hungarian Algorithm).
* **`LLMGenerator`:** Abstracted interface supporting **Ollama** (Local LLMs), **OpenAI** (GPT-4/5), and **Google GenAI** (Gemini).
* **`ReportGenerator`:** Produces professional PDF reports with semantic highlighting of matches and hallucinations.

## 🚀 Installation

### 1. Prerequisites

* Python 3.10+
* Ollama installed and running (if using local models).
* An OpenAI API Key (optional, if using GPT models).
* A Google GenAI API Key (optional, if using Gemini models).

### 2. Setup

Clone the repository and install dependencies:

```bash
git clone https://github.com/your-repo/rbac-generator.git
cd rbac-generator
pip install -r requirements.txt
```

### 3. Environment Variables

If using cloud models, set your API keys:

Linux/macOS:

```bash
export OPENAI_API_KEY="sk-..."
export GOOGLE_API_KEY="AIza..."
```

Windows (PowerShell):

```bash
$env:OPENAI_API_KEY="sk-..."
$env:GOOGLE_API_KEY="AIza..."
```

## 📂 Project Structure

```
├── Experiment_Results/         # Stores multi-run experiment data
├── generated_role_permissions/ # Temp storage for draft LLM outputs
├── app.py                      # Streamlit Web UI entry point
├── config.py                   # Central configuration & dynamic paths
├── knowledge_base_builder.py   # RAG PDF parser & embedder
├── llm_generator.py            # LLM Interface (Ollama/OpenAI/Google)
├── main.py                     # CLI entry point
├── pipeline_namespace.py       # Namespace creation & standardization
├── pipeline_validation.py      # Validation logic & metrics
├── report_generator.py         # PDF reporting engine
├── test.py                     # Multi-model experiment runner
├── analyze_results.py          # Experiment data aggregator
├── utils_data.py               # Data loading utilities
```

## 💻 Usage

### Option A: The Web UI (Recommended)

For a visual, interactive experience using Streamlit.

```bash
streamlit run app.py
```

Upload your Ground Truth CSVs and RAG PDF.

Configure Strategy (RAG, Few-Shot) and Model.

Run the pipeline and download reports instantly.

### Option B: The CLI (Single Run)

To run the pipeline once using the settings in config.py:

```bash
python main.py
```

### Option C: Multi-Model Experimentation

To benchmark multiple models over repeated runs:

```bash
python test.py
```

Analyze the data:

```bash
python analyze_results.py
```

## 📊 Methodology & Metrics

### 1. Generation Strategies

* Few-Shot: Uses random examples from the Ground Truth dataset to guide style.
* RAG: Retrieves chunks from the Azure documentation PDF to ground the generation in fact.
* Hybrid: Combines both.

### 2. Validation Metrics

* Alignment Score
* Precision
* Recall
* Jaccard Index
* Jensen-Shannon Divergence (JSD)
* Reuse Rate

## 📝 Input File Formats

### 1. Role Descriptions (CSV)
Columns: **Role Name, Description**

### 2. Permission Assignments (CSV)
Columns: **Role Name, Permission Description**

### 3. RAG Source (PDF)
A standard PDF document (e.g., Azure Graph API documentation).
