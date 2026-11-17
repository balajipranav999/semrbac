"""
================================================================================
report_generator.py

Contains the PDFReport (FPDF subclass) and ReportGenerator classes.
This module is responsible for taking the final validation JSON output
and generating a multi-page PDF report.

The report includes:
1.  A summary page with average metrics and advanced statistical metrics.
2.  A detailed, per-role page showing 1-to-1 matches, unmatched
    predictions, and uncovered ground truth permissions, with
    semantic highlighting.
================================================
"""

import json
from fpdf import FPDF
from sentence_transformers import util
import numpy as np


class PDFReport(FPDF):
    """
    Custom FPDF subclass for the report.
    Handles headers, footers, and custom cell/text writing.
    """

    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(0, 10, 'LLM Permission Generation Validation Report', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

    def chapter_title(self, title):
        """Creates a main title for a new page/section."""
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(230, 230, 230)  # Light grey background
        self.cell(0, 10, title, 0, 1, 'L', fill=True)
        self.ln(2)

    def section_title(self, title):
        """Creates a subtitle for a section (e.g., 'Matched Pairs')."""
        self.set_font('Arial', 'B', 11)
        self.cell(0, 10, title, 'B', 1)  # Title with bottom border
        self.ln(2)

    def metric_cell(self, name, value, is_percent=False):
        """Formats and prints a 'Name: Value' metric pair."""
        self.set_font('Arial', 'B', 10)
        self.cell(60, 8, name)  # Fixed width for name
        self.set_font('Arial', '', 10)
        if is_percent:
            val_str = f"{value:.2%}"
        elif isinstance(value, float):
            val_str = f"{value:.4f}"
        else:
            val_str = str(value)
        self.cell(0, 8, val_str)
        self.ln(6)  # Line spacing

    def write_highlighted_text(self, text1, text2, model, print_word, threshold):
        """
        Compares text1 and text2, then prints the `print_word` text
        with semantically similar words (to the other text) highlighted.
        """
        words1 = text1.split()
        words2 = text2.split()

        # Handle empty inputs gracefully
        if not words1 or not words2:
            self.set_font('Arial', '', 9)
            text_to_print = text1 if print_word == 'predicted' else text2
            self.write(5, text_to_print)
            self.ln()
            return

        # Embed words and get similarity matrix
        embeds1 = model.encode(words1, convert_to_tensor=True)
        embeds2 = model.encode(words2, convert_to_tensor=True)
        sim_matrix = util.pytorch_cos_sim(embeds1, embeds2).cpu().numpy()

        # Find which words have a match above the threshold
        # highlight1[i] is True if words1[i] matches any word in words2
        highlight1 = [np.max(sim_matrix[i, :]) > threshold for i in range(len(words1))]
        # highlight2[j] is True if words2[j] matches any word in words1
        highlight2 = [np.max(sim_matrix[:, j]) > threshold for j in range(len(words2))]

        words_to_print, highlights_to_use = (words1, highlight1) if print_word == 'predicted' else (words2, highlight2)

        # Print the words one by one, changing color/font if highlighted
        for i, word in enumerate(words_to_print):
            if highlights_to_use[i]:
                self.set_text_color(34, 139, 34)  # Green
                self.set_font('Arial', 'B', 9)
            else:
                self.set_text_color(0, 0, 0)  # Black
                self.set_font('Arial', '', 9)
            self.write(5, word + " ")

        self.ln()
        self.set_text_color(0, 0, 0)  # Reset color
        self.set_font('Arial', '', 10)  # Reset font


class ReportGenerator:
    """
    Generates a detailed PDF report from the validation results.
    """

    def __init__(self, config, sbert_model):
        self.config = config
        self.sbert_model = sbert_model
        self.pdf = PDFReport()  # Instantiate the custom PDF class
        self.pdf.set_auto_page_break(auto=True, margin=15)
        print("ReportGenerator initialized.")

    def create_report(self):
        """
        Loads the validation JSON and builds the complete PDF report.
        """
        print(f"Reading detailed results from '{self.config.VALIDATION_RESULTS_JSON}'...")
        try:
            with open(self.config.VALIDATION_RESULTS_JSON, 'r') as f:
                results = json.load(f)
        except FileNotFoundError:
            print(f"!! ERROR: Validation file not found: '{self.config.VALIDATION_RESULTS_JSON}'")
            return
        except json.JSONDecodeError:
            print(f"!! ERROR: Could not parse JSON from '{self.config.VALIDATION_RESULTS_JSON}'")
            return

        summary_metrics = results.get('summary_metrics', {})
        advanced_metrics = results.get('advanced_metrics', {})
        detailed_results = results.get('detailed_results_by_role', {})

        if not detailed_results:
            print("!! ERROR: No 'detailed_results_by_role' found in JSON. Cannot generate report.")
            return

        # --- Page 1: Summary ---
        self._add_summary_page(summary_metrics, advanced_metrics)

        # --- Subsequent Pages: Per-Role Details ---
        for role_name, data in detailed_results.items():
            self.pdf.add_page()
            self.pdf.chapter_title(f"Role: {role_name}")

            # --- Role-Specific Metrics ---
            self.pdf.metric_cell("Alignment Score:", data.get('alignment_score', 0))
            self.pdf.metric_cell("Precision:", data.get('precision', 0), is_percent=True)
            self.pdf.metric_cell("Recall:", data.get('recall', 0), is_percent=True)
            self.pdf.ln(5)

            # --- Matched Pairs ---
            matched_pairs = data.get('Matched Pairs', [])
            self.pdf.section_title(f"Matched Pairs ({len(matched_pairs)})")
            for pair in matched_pairs:
                self.pdf.set_font('Arial', 'BI', 9)
                self.pdf.cell(0, 10, "Predicted:", 0, 1)
                self.pdf.write_highlighted_text(pair['predicted'], pair['ground_truth'], self.sbert_model, 'predicted',
                                                self.config.REPORT_HIGHLIGHT_THRESHOLD)

                self.pdf.set_font('Arial', 'BI', 9)
                self.pdf.cell(0, 10, "Ground Truth:", 0, 1)
                self.pdf.write_highlighted_text(pair['predicted'], pair['ground_truth'], self.sbert_model,
                                                'ground_truth', self.config.REPORT_HIGHLIGHT_THRESHOLD)

                self.pdf.set_font('Arial', 'I', 9)
                self.pdf.cell(0, 5, f"(Similarity: {pair.get('similarity', 0):.4f})", 0, 1)
                self.pdf.ln(4)

            # --- Unmatched Predictions ---
            unmatched_preds = data.get('Unmatched Predictions', [])
            if unmatched_preds:
                self.pdf.section_title(f"Unmatched Predictions (Hallucinations) ({len(unmatched_preds)})")
                self.pdf.set_font('Arial', '', 9)
                self.pdf.set_text_color(220, 50, 50)  # Red
                for item in unmatched_preds:
                    self.pdf.multi_cell(
                        w=0,
                        h=5,
                        txt=f"- {item}"
                    )
                self.pdf.set_text_color(0, 0, 0)
                self.pdf.ln(4)

            # --- Unmatched Ground Truth ---
            unmatched_gt = data.get('Unmatched Ground Truth', [])
            if unmatched_gt:
                self.pdf.section_title(f"Uncovered Ground Truth (Misses) ({len(unmatched_gt)})")
                self.pdf.set_font('Arial', '', 9)
                self.pdf.set_text_color(255, 165, 0)  # Orange
                for item in unmatched_gt:
                    self.pdf.multi_cell(
                        w=0,
                        h=5,
                        txt=f"- {item}"
                    )
                self.pdf.set_text_color(0, 0, 0)
                self.pdf.ln(4)

        # --- Save the PDF ---
        print(f"Saving PDF report to '{self.config.VALIDATION_REPORT_PDF}'...")
        self.pdf.output(self.config.VALIDATION_REPORT_PDF)
        print("✅ Report generation complete.")

    def _add_summary_page(self, summary_metrics, advanced_metrics):
        """
        Creates the first page of the PDF with overall metrics.
        """
        self.pdf.add_page()
        self.pdf.chapter_title(f"Overall Run Summary (Strategy: {self.config.GENERATION_STRATEGY})")

        # --- Section 1: Average Validation Metrics ---
        self.pdf.section_title("Average Validation Metrics")
        self.pdf.metric_cell("Avg. Alignment Score:", summary_metrics.get('avg_alignment_score', 0))
        self.pdf.metric_cell("Avg. Precision:", summary_metrics.get('avg_precision', 0), is_percent=True)
        self.pdf.metric_cell("Avg. Recall:", summary_metrics.get('avg_recall', 0), is_percent=True)
        self.pdf.ln(5)

        # --- Section 2: Advanced Statistical Metrics ---
        self.pdf.section_title("Advanced Statistical Metrics")
        self.pdf.metric_cell("Keyword Jaccard Index:", advanced_metrics.get('keyword_jaccard', 0))
        self.pdf.metric_cell("JS Divergence (Word Dist.):", advanced_metrics.get('js_divergence', 0))
        self.pdf.ln(3)

        # Ground Truth Reuse
        self.pdf.set_font('Arial', 'B', 10)
        self.pdf.cell(0, 8, "Ground Truth Reuse Stats:", 0, 1)
        self.pdf.set_font('Arial', '', 10)
        self.pdf.cell(10, 8, "")  # Indent
        self.pdf.cell(0, 8, f"Total Assignments: {advanced_metrics.get('ground_truth_total_assignments', 'N/A')}", 0, 1)
        self.pdf.cell(10, 8, "")  # Indent
        self.pdf.cell(0, 8, f"Unique Permissions: {advanced_metrics.get('ground_truth_unique_permissions', 'N/A')}", 0,
                      1)
        self.pdf.metric_cell("    Reuse Rate:", advanced_metrics.get('ground_truth_reuse', 0))
        self.pdf.ln(3)

        # Generated Reuse
        self.pdf.set_font('Arial', 'B', 10)
        self.pdf.cell(0, 8, "Generated Reuse Stats:", 0, 1)
        self.pdf.set_font('Arial', '', 10)
        self.pdf.cell(10, 8, "")  # Indent
        self.pdf.cell(0, 8, f"Total Assignments: {advanced_metrics.get('generated_total_assignments', 'N/A')}", 0, 1)
        self.pdf.cell(10, 8, "")  # Indent
        self.pdf.cell(0, 8, f"Unique Permissions: {advanced_metrics.get('generated_unique_permissions', 'N/A')}", 0, 1)
        self.pdf.metric_cell("    Reuse Rate:", advanced_metrics.get('generated_reuse', 0))