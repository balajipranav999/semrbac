"""
================================================================================
knowledge_base_builder.py  -  builds the optional knowledge base for RAG

The knowledge base is a list of permission entries that the model can look up
while it drafts a role. It is optional: the zero-shot and few-shot strategies
do not use it.

Sources (KB_SOURCE_FILE):
  .pdf  Permission documentation.
        KB_MODE "permissions"  keeps only the permission entries: the permission
                               name, its display text and its description. It
                               reads tables laid out as a permission heading
                               followed by DisplayText / Description rows (the
                               Microsoft Graph permissions reference). Identifiers,
                               consent flags, request examples and every other
                               page are skipped.
        KB_MODE "text"         any PDF: the text is cut into overlapping
                               windows of KB_CHUNK_SIZE sentences.
        KB_MODE "auto"         "permissions" if such entries are found, else "text".
        KB_PAGES               limits the pages read, e.g. "1-336" (1-based).
  .csv  A permission catalogue: one row per permission, with a name column and a
        description column. Do not use the ground-truth role-permission file here.
        KB_CONTEXT_COLUMN      optional column (e.g. "service" in the AWS catalogue)
                               whose value is put before the text when it is
                               embedded ("dynamodb: Grants permission to ..."), so
                               a search for a service finds its actions even when
                               their description does not name the service.

Output:
  KNOWLEDGE_BASE_CHUNKS      JSON list of {"name": ..., "text": ...} (+ "context")
  KNOWLEDGE_BASE_EMBEDDINGS  Sentence-BERT vector of every "context: text" (NPY)

    python semrbac/generator/main.py build-kb
================================================================================
"""

import json
import os
import re

import numpy as np
import pandas as pd

LABELS = ("Category", "Identifier", "DisplayText", "Description", "AdminConsentRequired")
KEPT_LABELS = ("DisplayText", "Description")
PERMISSION_NAME = re.compile(r"^[A-Za-z][\w\-]*(?:[.:/][\w\-*]+)+$")  # e.g. User.Read.All, s3:GetObject
HEADING_MIN_SIZE = 14      # permission headings are set in a larger font than the table text
LABEL_COLUMN_MAX_X = 150   # row labels sit in the left column of each table
NO_USER_PHRASES = re.compile(r",?\s*(without a signed[- ]in user|on behalf of the signed[- ]in user)\.?\s*$",
                             re.IGNORECASE)


# =============================================================================
# ENTRY POINT
# =============================================================================

def build(cfg=None, sbert_model=None, log=print):
    """Builds and saves the knowledge base. Returns the list of entries."""
    if cfg is None:
        from config import config as cfg
    source = cfg.KB_SOURCE_FILE
    log(f"--- Building knowledge base from '{source}' ---")
    if not source or not os.path.exists(source):
        raise FileNotFoundError(f"Knowledge-base source not found: {source}")

    entries = extract_entries(source, cfg.KB_MODE, cfg.KB_PAGES, cfg.KB_CHUNK_SIZE, cfg.KB_CHUNK_OVERLAP, log,
                              getattr(cfg, "KB_CONTEXT_COLUMN", None))
    if not entries:
        raise ValueError("No entries were extracted. Check KB_MODE, KB_PAGES and the source file.")

    if sbert_model is None:
        from sentence_transformers import SentenceTransformer
        log(f"Loading Sentence-BERT model '{cfg.SBERT_MODEL_NAME}'...")
        sbert_model = SentenceTransformer(cfg.SBERT_MODEL_NAME)
    log(f"Embedding {len(entries)} entries...")
    embeddings = sbert_model.encode([embedding_text(e) for e in entries], show_progress_bar=False)

    os.makedirs(os.path.dirname(cfg.KNOWLEDGE_BASE_CHUNKS), exist_ok=True)
    with open(cfg.KNOWLEDGE_BASE_CHUNKS, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=1, ensure_ascii=False)
    np.save(cfg.KNOWLEDGE_BASE_EMBEDDINGS, np.asarray(embeddings, dtype=np.float32))
    log(f"Saved {len(entries)} entries to {cfg.KNOWLEDGE_BASE_CHUNKS}")
    return entries


def embedding_text(entry):
    """The text that is embedded: the entry text, after its context if it has one."""
    return f"{entry['context']}: {entry['text']}" if entry.get("context") else entry["text"]


def extract_entries(source, mode="auto", pages=None, chunk_size=5, chunk_overlap=2, log=print,
                    context_column=None):
    """Source file -> list of {"name", "text"} entries (no embeddings)."""
    if source.lower().endswith(".csv"):
        return _csv_entries(source, log, context_column)
    import pymupdf
    doc = pymupdf.open(source)
    try:
        page_numbers = parse_pages(pages, doc.page_count)
        if mode in ("permissions", "auto"):
            entries = _permission_entries(doc, page_numbers)
            log(f"  -> Permission entries found: {len(entries)}")
            if entries or mode == "permissions":
                return entries
            log("  -> No permission tables found; falling back to text chunks.")
        return _text_entries(doc, page_numbers, chunk_size, chunk_overlap, log)
    finally:
        doc.close()


def parse_pages(pages, page_count):
    """'1-336,400' -> zero-based page indexes. None or '' -> every page."""
    if not pages:
        return list(range(page_count))
    result = []
    for part in str(pages).split(","):
        part = part.strip()
        if not part:
            continue
        start, _, end = part.partition("-")
        start = int(start)
        end = int(end) if end else start
        result.extend(range(max(start, 1) - 1, min(end, page_count)))
    return result


# =============================================================================
# 1. PERMISSION TABLES (e.g. the Microsoft Graph permissions reference)
# =============================================================================

def _page_lines(page):
    """(y, x, font size, text) for every text line on a page, top to bottom."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if "docons" not in s["font"].lower()]  # icon font
            text = "".join(s["text"] for s in spans).strip()
            if not text or text == "Expand table":
                continue
            lines.append((round(line["bbox"][1]), line["bbox"][0], max(s["size"] for s in spans), text))
    return sorted(lines)


def _join(parts):
    """Joins wrapped table lines; 'backed-' + 'up' -> 'backed-up'."""
    text = ""
    for part in parts:
        if text.endswith("-") and text[-2:-1].isalpha():
            text += part
        else:
            text = f"{text} {part}" if text else part
    return " ".join(text.split())


def _permission_entries(doc, page_numbers):
    """A table that runs onto the next page repeats its header row there; the lines
    under that repeated header continue the row that was cut (continued_label)."""
    entries, current, label, columns = [], None, None, []
    header_y, continued_label = None, None
    for pno in page_numbers:
        for y, x, size, text in _page_lines(doc[pno]):
            if size >= HEADING_MIN_SIZE:
                current, label, columns, continued_label = None, None, [], None
                if PERMISSION_NAME.match(text):
                    current = {"name": text, "cells": {}}
                    entries.append(current)
                continue
            if current is None:
                continue
            if x < LABEL_COLUMN_MAX_X:
                if text == "Category":
                    continued_label, header_y, columns = label, y, []
                label = text if text in LABELS else None
                continue
            row = label
            if label == "Category":
                if abs(y - header_y) <= 3:               # header row: column names and positions
                    columns.append((x, text))
                    continue
                row = continued_label                    # rest of a row cut by a page break
            if row in KEPT_LABELS and columns:
                column = min(columns, key=lambda c: abs(c[0] - x))[1]
                current["cells"].setdefault((row, column), []).append(text)
    return [e for e in (_entry_text(raw) for raw in entries) if e]


def _entry_text(raw):
    """Prefers the Application column (organisation-wide wording), else the first other column."""
    cells = {key: _join(parts) for key, parts in raw["cells"].items()}
    cells = {key: value for key, value in cells.items() if value.strip(" -")}   # '-' = not available
    column_order = sorted({c for _, c in cells}, key=lambda c: (c != "Application", c))

    def pick(label):
        for column in column_order:
            if cells.get((label, column)):
                return cells[(label, column)]
        return ""

    display = pick("DisplayText").rstrip(".")
    description = NO_USER_PHRASES.sub(".", pick("Description")).strip()
    if not display and not description:
        return None
    text = f"{display}. {description}" if display and description else (display or description)
    return {"name": raw["name"], "text": text}


# =============================================================================
# 2. ANY PDF: SENTENCE WINDOWS
# =============================================================================

def _sentences(text):
    try:
        import nltk
        try:
            nltk.data.find("tokenizers/punkt_tab")
        except LookupError:
            nltk.download("punkt_tab", quiet=True)
        return nltk.sent_tokenize(text)
    except Exception:
        return re.split(r"(?<=[.!?])\s+", text)


def _text_entries(doc, page_numbers, chunk_size, chunk_overlap, log):
    text = " ".join(doc[p].get_text("text") for p in page_numbers)
    text = " ".join(text.split())
    sentences = _sentences(text)
    step = max(chunk_size - chunk_overlap, 1)
    entries = []
    for i in range(0, len(sentences), step):
        chunk = " ".join(sentences[i:i + chunk_size])
        if len(chunk) > 100:                             # drop fragments such as headers
            entries.append({"name": None, "text": chunk})
    log(f"  -> Text chunks: {len(entries)}")
    return entries


# =============================================================================
# 3. CSV PERMISSION CATALOGUE
# =============================================================================

NAME_COLUMNS = ("permission", "permission(action)", "action", "name", "permission id", "permission_id")
TEXT_COLUMNS = ("description", "permission description", "permission_description", "displaytext")


def _csv_entries(path, log, context_column=None):
    df = pd.read_csv(path)
    lower = {c.lower().strip(): c for c in df.columns}
    text_col = next((lower[c] for c in TEXT_COLUMNS if c in lower), df.columns[-1])
    name_col = next((lower[c] for c in NAME_COLUMNS if c in lower and lower[c] != text_col), None)
    context_col = lower.get(context_column.lower().strip()) if context_column else None
    if context_column and context_col is None:
        raise ValueError(f"KB_CONTEXT_COLUMN '{context_column}' is not a column of {path}")
    df = df.dropna(subset=[text_col])
    df = df.drop_duplicates(subset=[name_col] if name_col else [text_col])
    entries = []
    for _, row in df.iterrows():
        entry = {"name": (str(row[name_col]) if name_col else None), "text": str(row[text_col]).strip()}
        if context_col is not None and pd.notna(row[context_col]):
            entry["context"] = str(row[context_col]).strip()
        entries.append(entry)
    log(f"  -> Catalogue entries: {len(entries)}")
    return entries


if __name__ == "__main__":
    build()
