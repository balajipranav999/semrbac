"""
================================================================================
knowledge_base_builder.py

This module is responsible for creating the RAG knowledge base from a source PDF.
It is called by main.py if a RAG strategy is selected and the
knowledge base files are missing.
================================================================================
"""

import fitz  # PyMuPDF
import re
import numpy as np
from sentence_transformers import SentenceTransformer
import json
import nltk
from config import config  # Import our central config


def build():
    """Main function to build and save the knowledge base."""
    print("--- Starting Knowledge Base Builder ---")

    # 1. Extract and Clean
    raw_text = _extract_and_clean_text(config.PDF_SOURCE_FILE)

    # 2. Chunk
    text_chunks = _chunk_text(
        raw_text,
        config.KB_CHUNK_SIZE,
        config.KB_CHUNK_OVERLAP
    )

    if not text_chunks:
        print("!! ERROR: No text chunks were created. Check the PDF content.")
        return

    # 3. Embed
    print(f"Loading SBERT model '{config.SBERT_MODEL_NAME}' to create embeddings...")
    model = SentenceTransformer(config.SBERT_MODEL_NAME)
    chunk_embeddings = model.encode(text_chunks, show_progress_bar=True)

    # 4. Store
    try:
        with open(config.KNOWLEDGE_BASE_CHUNKS, "w", encoding='utf-8') as f:
            json.dump(text_chunks, f, indent=4)

        np.save(config.KNOWLEDGE_BASE_EMBEDDINGS, chunk_embeddings)

        print("\n✅ Knowledge Base successfully created!")
        print(f"-> Saved chunks to: {config.KNOWLEDGE_BASE_CHUNKS}")
        print(f"-> Saved embeddings to: {config.KNOWLEDGE_BASE_EMBEDDINGS}")

    except Exception as e:
        print(f"!! ERROR saving knowledge base files: {e}")


def _extract_and_clean_text(pdf_path):
    """Extracts and cleans text from the PDF."""
    print(f"Reading and cleaning text from '{pdf_path}'...")
    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        print(f"!! FATAL ERROR: Could not open PDF file at '{pdf_path}'. {e}")
        print("Please ensure the file exists and is a valid PDF.")
        raise

    full_text = ""
    for page in doc:
        full_text += page.get_text("text")
    doc.close()

    # Basic cleaning
    cleaned_text = re.sub(r'\n{2,}', '\n', full_text)  # Collapse multiple newlines
    cleaned_text = cleaned_text.replace('\n', ' ')  # Replace single newlines with spaces
    cleaned_text = " ".join(cleaned_text.split())  # Normalize all whitespace
    print(f"  -> Extracted {len(cleaned_text)} characters.")
    return cleaned_text


def _chunk_text(text, chunk_size, chunk_overlap):
    """Splits the text into smaller, overlapping chunks based on sentences."""
    print("Chunking text into overlapping sentences...")

    # Ensure NLTK 'punkt' is downloaded (should be in config, but good to check)
    try:
        nltk.data.find('tokenizers/punkt')
    except nltk.downloader.DownloadError:
        print("Downloading NLTK 'punkt' model...")
        nltk.download('punkt')

    sentences = nltk.sent_tokenize(text)

    chunks = []
    # Use a sliding window to create overlapping chunks
    for i in range(0, len(sentences), chunk_size - chunk_overlap):
        chunk = " ".join(sentences[i:i + chunk_size])
        # Filter out very short, likely irrelevant chunks
        if len(chunk.strip()) > 100:  # Simple filter for quality
            chunks.append(chunk)

    print(f"Created {len(chunks)} text chunks.")
    return chunks


if __name__ == "__main__":
    # This allows you to run this file directly to test/rebuild the KB
    build()