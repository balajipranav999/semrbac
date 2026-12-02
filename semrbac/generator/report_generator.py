"""
================================================================================
report_generator.py  -  PDF report of one validation result

Page 1: averages over all roles and the corpus metrics.
Then one page per role: the matched pairs (words that also occur, by meaning,
in the partner permission are shown in green), the generated permissions with
no partner, and the real permissions with no partner.
================================================================================
"""

import json

import numpy as np
from fpdf import FPDF
from sentence_transformers import util


def _latin1(text):
    """The built-in PDF fonts only cover Latin-1."""
    return str(text).replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"') \
        .replace("\u201d", '"').replace("\u2013", "-").replace("\u2014", "-") \
        .encode("latin-1", "replace").decode("latin-1")


class PDFReport(FPDF):

    def header(self):
        self.set_font("Arial", "B", 15)
        self.cell(0, 10, "Generated Role Permissions: Validation Report", 0, 1, "C")
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", 0, 0, "C")

    def chapter_title(self, title):
        self.set_font("Arial", "B", 12)
        self.set_fill_color(230, 230, 230)
        self.cell(0, 10, _latin1(title), 0, 1, "L", fill=True)
        self.ln(2)

    def section_title(self, title):
        self.set_font("Arial", "B", 11)
        self.cell(0, 10, _latin1(title), "B", 1)
        self.ln(2)

    def metric_cell(self, name, value, is_percent=False):
        self.set_font("Arial", "B", 10)
        self.cell(70, 8, _latin1(name))
        self.set_font("Arial", "", 10)
        if isinstance(value, (int, float)) and is_percent:
            text = f"{value:.2%}"
        elif isinstance(value, float):
            text = f"{value:.4f}"
        else:
            text = str(value)
        self.cell(0, 8, text)
        self.ln(6)

    def bullet_list(self, items, color):
        self.set_font("Arial", "", 9)
        self.set_text_color(*color)
        for item in items:
            self.multi_cell(0, 5, _latin1(f"- {item}"))
        self.set_text_color(0, 0, 0)
        self.ln(4)

    def highlighted(self, words, highlight):
        for word, on in zip(words, highlight):
            self.set_text_color(*((34, 139, 34) if on else (0, 0, 0)))
            self.set_font("Arial", "B" if on else "", 9)
            self.write(5, _latin1(word) + " ")
        self.ln()
        self.set_text_color(0, 0, 0)


class ReportGenerator:

    def __init__(self, config, sbert_model, results_file=None, report_file=None, log=print):
        self.config = config
        self.sbert_model = sbert_model
        self.results_file = results_file or config.VALIDATION_RESULTS_JSON
        self.report_file = report_file or config.VALIDATION_REPORT_PDF
        self.log = log

    def create_report(self):
        with open(self.results_file, encoding="utf-8") as f:
            results = json.load(f)
        detailed = results.get("detailed_results_by_role", {})
        if not detailed:
            self.log("!! No per-role results; no report written.")
            return None

        pdf = PDFReport()
        pdf.set_auto_page_break(auto=True, margin=15)
        self._summary_page(pdf, results)
        for role, data in detailed.items():
            pdf.add_page()
            pdf.chapter_title(f"Role: {role}")
            pdf.metric_cell("Alignment score:", data.get("alignment_score", 0))
            pdf.metric_cell("Precision:", data.get("precision", 0), is_percent=True)
            pdf.metric_cell("Recall:", data.get("recall", 0), is_percent=True)
            pdf.metric_cell("Generated / real permissions:",
                            f"{data.get('Predicted Count')} / {data.get('Ground Truth Count')}")
            pdf.ln(5)

            pairs = data.get("Matched Pairs", [])
            pdf.section_title(f"Matched pairs ({len(pairs)})")
            for pair in pairs:
                gen_hl, real_hl = self._word_highlights(pair["predicted"], pair["ground_truth"])
                pdf.set_font("Arial", "BI", 9)
                pdf.cell(0, 6, "Generated:", 0, 1)
                pdf.highlighted(pair["predicted"].split(), gen_hl)
                pdf.set_font("Arial", "BI", 9)
                pdf.cell(0, 6, "Real:", 0, 1)
                pdf.highlighted(pair["ground_truth"].split(), real_hl)
                pdf.set_font("Arial", "I", 9)
                pdf.cell(0, 5, f"(similarity {pair.get('similarity', 0):.4f})", 0, 1)
                pdf.ln(3)

            extra = data.get("Unmatched Predictions", [])
            if extra:
                pdf.section_title(f"Generated, no real partner ({len(extra)})")
                pdf.bullet_list(extra, (220, 50, 50))
            missed = data.get("Unmatched Ground Truth", [])
            if missed:
                pdf.section_title(f"Real, not generated ({len(missed)})")
                pdf.bullet_list(missed, (230, 140, 0))

        pdf.output(self.report_file)
        self.log(f"Saved the PDF report to {self.report_file}")
        return self.report_file

    def _word_highlights(self, text1, text2):
        words1, words2 = text1.split(), text2.split()
        if not words1 or not words2:
            return [False] * len(words1), [False] * len(words2)
        sim = util.pytorch_cos_sim(self.sbert_model.encode(words1, convert_to_tensor=True),
                                   self.sbert_model.encode(words2, convert_to_tensor=True)).cpu().numpy()
        t = self.config.REPORT_HIGHLIGHT_THRESHOLD
        return list(np.max(sim, axis=1) > t), list(np.max(sim, axis=0) > t)

    def _summary_page(self, pdf, results):
        summary = results.get("summary_metrics", {})
        corpus = results.get("advanced_metrics", {})
        pdf.add_page()
        pdf.chapter_title(f"Summary: {results.get('method', self.config.GENERATION_STRATEGY)}")
        pdf.section_title("Averages over roles")
        pdf.metric_cell("Roles compared:", summary.get("roles_compared", len(results.get("detailed_results_by_role", {}))))
        pdf.metric_cell("Alignment score:", summary.get("avg_alignment_score", 0))
        pdf.metric_cell("Precision:", summary.get("avg_precision", 0), is_percent=True)
        pdf.metric_cell("Recall:", summary.get("avg_recall", 0), is_percent=True)
        pdf.metric_cell("Match F1 (similarity >= threshold):", summary.get("avg_match_f1", 0))
        pdf.ln(5)
        pdf.section_title("Over all roles")
        pdf.metric_cell("Keyword Jaccard:", corpus.get("keyword_jaccard", 0))
        pdf.metric_cell("JS divergence (words):", corpus.get("js_divergence", 0))
        pdf.metric_cell("Real: assignments / distinct:",
                        f"{corpus.get('ground_truth_total_assignments')} / {corpus.get('ground_truth_unique_permissions')}")
        pdf.metric_cell("Real: reuse rate:", corpus.get("ground_truth_reuse", 0))
        pdf.metric_cell("Generated: assignments / distinct:",
                        f"{corpus.get('generated_total_assignments')} / {corpus.get('generated_unique_permissions')}")
        pdf.metric_cell("Generated: reuse rate:", corpus.get("generated_reuse", 0))
