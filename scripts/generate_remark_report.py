"""
CRM Remark Report Generator
============================
Runs 25 sample remarks through the full pipeline:
  - Rule Engine (Tier 1)
  - Heuristic Filter (Tier 2)
  - Sentence-Transformer Semantic Scorer (Tier 3)
  - Typing Assist: Spell Check, Context Hints, Completions
  - Suggestion Service (Local LLM -> GPT-4o -> Fallback)

Exports a formatted Excel report for manager review.

Usage (from project root):
    .venv\\Scripts\\python.exe scripts\\generate_remark_report.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# -- Make sure the project root is importable
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env before importing settings
from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

# -- Project imports
from app.config import Settings
from app.models.schemas import ValidityLabel
from app.services.heuristic_filter import HeuristicFilter
from app.services.preprocessing import normalize_remark
from app.services.rule_engine import RuleEngine
from app.services.semantic_scorer import SentenceTransformerScorer
from app.services.suggestion_service import SuggestionService
from app.services.typing_assist_service import TypingAssistService

# -- 25 Sample remarks
REMARKS: list[str] = [
    "Rajni asked me to call back in an hour",
    "I had a discussion with Jim, He said send an email and he will review and let us know if he can come for discussion with us next week. He also asked about if we are Infor Channel Partner",
    "Had a discussion iwth Nitin Tatu.. They were basically looking for a full time employee and also mentioned that they can not work with somebody who does not have US presence",
    "Rajni said she will share our information with the NEW CIO and contact us whenever they need our assistance",
    "We have fixed the meeting with new CFO Matt Distel , They need someone who has experience with different configurations and knows CSI reporting in depth.",
    "At this moment , they don't want to continue with us. He will contact us if he finds any project .",
    "We have recieved the first payment , but no project is done so far. There is always some access issue",
    "Email sent to Logan",
    "Follow up email sent to Ken SMith",
    "Nitin said they decided to hire some onsite resource. He said he will let me know if anything changes.",
    "Had a discussion with Jim , He asked to share the PPT once again and he will contact us whenever he find any project for us",
    "The opearator is not directing. Need to find the direct number.",
    "Had a discussion with Todd , He said to be in touch ..no immediate requirement",
    "Need to follow up",
    "They are using Epicor ERP",
    "They do not use SyteLine. They are suing SAP",
    "Follow up",
    "We have to reach Stuart lay for upcoming projects",
    "We have to reach Laura and Matt for the further requirements",
    "We have to reach Edward for further updates",
    "We have to reach Danny Cabera for the conference call",
    "We have emailed again for the projects",
    "we face a fixed a call with Matt, as they need some assistance in some requirement",
    "they have remove there it department",
    "the new number is 7033440386",
]

LABEL_DISPLAY = {
    ValidityLabel.VALID: "VALID",
    ValidityLabel.NEEDS_IMPROVEMENT: "NEEDS IMPROVEMENT",
    ValidityLabel.INVALID: "INVALID",
}

LABEL_COLOR = {
    "VALID": "C6EFCE",
    "NEEDS IMPROVEMENT": "FFEB9C",
    "INVALID": "FFC7CE",
}


def _semantic_reason(classification: ValidityLabel, remark: str) -> tuple[str, str]:
    word_count = len(remark.split())
    if classification == ValidityLabel.VALID:
        return (
            "SUFFICIENT_SALES_DETAIL",
            "The remark contains meaningful customer or sales context with enough detail to be useful in the CRM.",
        )
    if classification == ValidityLabel.NEEDS_IMPROVEMENT:
        if word_count <= 5:
            return (
                "VAGUE_OR_INCOMPLETE",
                "The remark appears sales-related, but is too vague to clearly capture the customer response, outcome, or next action.",
            )
        return (
            "INCOMPLETE_SALES_DETAIL",
            "The remark contains useful sales context but would benefit from clearer outcome, customer response, or next-action detail.",
        )
    return (
        "LOW_USEFUL_SALES_INFORMATION",
        "The remark does not provide enough meaningful customer or sales information for reliable CRM use.",
    )


def run_pipeline(
    remark: str,
    rule_engine: RuleEngine,
    heuristic_filter: HeuristicFilter,
    semantic_scorer: SentenceTransformerScorer,
    typing_assist: TypingAssistService,
    suggestion_service: SuggestionService,
) -> dict:
    """Run one remark through the full pipeline and return a result dict."""
    t0 = time.perf_counter()
    normalized = normalize_remark(remark)

    # Tier 1: Rule Engine
    rule_result = rule_engine.evaluate(normalized)
    if rule_result.matched:
        classification = ValidityLabel.INVALID
        confidence = 1.0
        classified_by = "Rule Engine"
        reason_code = rule_result.rule_code or "RULE_REJECTED"
        reason = rule_result.reason or "Failed deterministic rule check."
        scores = None
    else:
        # Tier 2: Heuristic Filter
        heuristic_result = heuristic_filter.evaluate(normalized)
        if heuristic_result.matched:
            classification = (
                ValidityLabel.INVALID
                if heuristic_result.label == "invalid"
                else ValidityLabel.NEEDS_IMPROVEMENT
            )
            confidence = 0.95
            classified_by = "Heuristic Filter"
            reason_code = heuristic_result.code or "HEURISTIC_REJECTED"
            reason = heuristic_result.reason or "Failed structural quality check."
            scores = None
        else:
            # Tier 3: Sentence-Transformer Semantic Scorer
            classification, confidence, scores = semantic_scorer.classify(normalized)
            classified_by = "Semantic Scorer (ML)"
            reason_code, reason = _semantic_reason(classification, normalized)

    # Suggestion Service
    suggestions, suggestion_source = suggestion_service.generate(
        normalized, classification, reason, enabled_for_request=True
    )

    # Typing Assist
    assist = typing_assist.assist(remark)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Format scores
    if scores:
        score_str = (
            f"Valid={scores.valid:.2%}  "
            f"Needs={scores.needs_improvement:.2%}  "
            f"Invalid={scores.invalid:.2%}"
        )
    else:
        score_str = "N/A (decided by rules)"

    # Format spell errors
    spell_errors = assist.get("spell_errors", [])
    if spell_errors:
        spell_str = "; ".join(
            f"{e['word']} -> {', '.join(e['suggestions'][:2]) or 'no suggestion'}"
            for e in spell_errors
        )
    else:
        spell_str = "None"

    # Format context hints
    hints = assist.get("context_hints", [])
    hints_str = "\n".join(f"- {h['message']}" for h in hints) if hints else "None"

    # Format completions
    completions = assist.get("completions", [])
    completions_str = (
        "\n".join(f"- {c['text']} (score={c['score']:.2f})" for c in completions)
        if completions else "No completion suggestions"
    )

    sugg_1 = suggestions[0] if len(suggestions) > 0 else "N/A"
    sugg_2 = suggestions[1] if len(suggestions) > 1 else "N/A"
    sugg_src = suggestion_source.value if suggestion_source else "unknown"

    return {
        "remark": remark,
        "normalized": normalized,
        "classification": LABEL_DISPLAY[classification],
        "confidence": f"{confidence:.1%}",
        "classified_by": classified_by,
        "reason_code": reason_code,
        "reason": reason,
        "scores": score_str,
        "spell_errors": spell_str,
        "missing_elements": hints_str,
        "completions": completions_str,
        "suggestion_1": sugg_1,
        "suggestion_2": sugg_2,
        "suggestion_source": sugg_src,
        "processing_ms": f"{elapsed_ms:.0f} ms",
    }


def export_excel(rows: list[dict], output_path: Path) -> None:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Remark Analysis"

    columns = [
        ("#",                                4),
        ("Original Remark",                 55),
        ("Classification",                  20),
        ("Confidence",                      12),
        ("Classified By",                   20),
        ("Reason Code",                     24),
        ("Reason / Explanation",            55),
        ("Score Breakdown (ML only)",       40),
        ("Spell Errors Found",              40),
        ("Missing Elements (Typing Assist)", 50),
        ("Phrase Completions",              50),
        ("Improved Suggestion 1",           55),
        ("Improved Suggestion 2",           55),
        ("Suggestion Source",               18),
        ("Processing Time",                 15),
    ]

    header_fill  = PatternFill("solid", fgColor="1F3864")
    header_font  = Font(name="Calibri", bold=True, color="FFFFFF", size=10)
    title_fill   = PatternFill("solid", fgColor="2E75B6")
    title_font   = Font(name="Calibri", bold=True, color="FFFFFF", size=13)
    body_font    = Font(name="Calibri", size=10)
    center_align = Alignment(horizontal="center", vertical="top", wrap_text=True)
    left_align   = Alignment(horizontal="left",   vertical="top", wrap_text=True)
    thin         = Side(style="thin", color="BBBBBB")
    border       = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Title
    ws.merge_cells(f"A1:{get_column_letter(len(columns))}1")
    c = ws["A1"]
    c.value     = "CRM Remark Quality Analysis Report  -  Manager Review"
    c.fill      = title_fill
    c.font      = title_font
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # Sub-header
    ws.merge_cells(f"A2:{get_column_letter(len(columns))}2")
    c2 = ws["A2"]
    c2.value     = f"Model: all-MiniLM-L6-v2 (Sentence-Transformer)  |  Total Remarks: {len(rows)}"
    c2.fill      = PatternFill("solid", fgColor="D6E4F0")
    c2.font      = Font(name="Calibri", italic=True, size=9, color="1F3864")
    c2.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 16

    # Column headers
    for ci, (col_name, col_width) in enumerate(columns, start=1):
        cell = ws.cell(row=3, column=ci, value=col_name)
        cell.fill      = header_fill
        cell.font      = header_font
        cell.alignment = center_align
        cell.border    = border
        ws.column_dimensions[get_column_letter(ci)].width = col_width
    ws.row_dimensions[3].height = 32
    ws.freeze_panes = "A4"

    # Data rows
    for ri, row in enumerate(rows, start=4):
        data_row = [
            ri - 3,
            row["remark"],
            row["classification"],
            row["confidence"],
            row["classified_by"],
            row["reason_code"],
            row["reason"],
            row["scores"],
            row["spell_errors"],
            row["missing_elements"],
            row["completions"],
            row["suggestion_1"],
            row["suggestion_2"],
            row["suggestion_source"],
            row["processing_ms"],
        ]

        label = row["classification"]
        label_fill = PatternFill("solid", fgColor=LABEL_COLOR.get(label, "FFFFFF"))
        alt_fill   = PatternFill("solid", fgColor="F5F5F5" if ri % 2 == 0 else "FFFFFF")

        for ci, value in enumerate(data_row, start=1):
            cell = ws.cell(row=ri, column=ci, value=value)
            cell.font   = body_font
            cell.border = border
            if ci == 3:   # classification column
                cell.fill = label_fill
                cell.font = Font(name="Calibri", bold=True, size=10)
                cell.alignment = center_align
            elif ci in (1, 4, 15):  # #, confidence, time
                cell.fill = alt_fill
                cell.alignment = center_align
            else:
                cell.fill = alt_fill
                cell.alignment = left_align

        ws.row_dimensions[ri].height = 75

    # Summary sheet
    ws2 = wb.create_sheet("Summary")
    valid_c   = sum(1 for r in rows if r["classification"] == "VALID")
    needs_c   = sum(1 for r in rows if r["classification"] == "NEEDS IMPROVEMENT")
    invalid_c = sum(1 for r in rows if r["classification"] == "INVALID")
    total     = len(rows)

    ws2.merge_cells("A1:C1")
    ws2["A1"].value     = "CRM Remark Quality Summary"
    ws2["A1"].font      = Font(name="Calibri", bold=True, size=14, color="1F3864")
    ws2["A1"].fill      = PatternFill("solid", fgColor="D6E4F0")
    ws2["A1"].alignment = Alignment(horizontal="center")
    ws2.row_dimensions[1].height = 26

    summary_rows = [
        ("Category",              "Count", "Percentage"),
        ("Valid",                 valid_c,   f"{valid_c/total:.1%}"),
        ("Needs Improvement",     needs_c,   f"{needs_c/total:.1%}"),
        ("Invalid",               invalid_c, f"{invalid_c/total:.1%}"),
        ("Total Remarks",         total,     "100%"),
    ]
    colors = ["1F3864", "C6EFCE", "FFEB9C", "FFC7CE", "D6E4F0"]
    text_colors = ["FFFFFF", "000000", "000000", "000000", "000000"]
    for r_i, (a, b, c_val) in enumerate(summary_rows, start=2):
        for c_i, val in enumerate([a, b, c_val], start=1):
            cell = ws2.cell(row=r_i, column=c_i, value=val)
            cell.fill      = PatternFill("solid", fgColor=colors[r_i - 2])
            cell.font      = Font(name="Calibri", bold=(r_i == 2), size=11, color=text_colors[r_i-2])
            cell.border    = border
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws2.row_dimensions[r_i].height = 22

    ws2.column_dimensions["A"].width = 26
    ws2.column_dimensions["B"].width = 12
    ws2.column_dimensions["C"].width = 14

    wb.save(output_path)
    print(f"\n Excel report saved -> {output_path}")


def main() -> None:
    print("=" * 70)
    print("  CRM Remark Report Generator")
    print("=" * 70)

    settings = Settings()

    print("\n[1/5] Loading Rule Engine...")
    rule_engine = RuleEngine()

    print("[2/5] Loading Heuristic Filter...")
    heuristic_filter = HeuristicFilter()

    print("[3/5] Loading Semantic Scorer (sentence-transformers)...")
    scorer = SentenceTransformerScorer(settings)
    scorer.ensure_loaded()

    print("[4/5] Loading Typing Assist Service...")
    typing_assist = TypingAssistService()

    print("[5/5] Loading Suggestion Service...")
    local_llm = None
    if settings.local_llm_enabled:
        try:
            from app.services.local_llm_service import LocalLLMService
            local_llm = LocalLLMService(settings)
            if local_llm.available:
                print("     -> Local GGUF LLM available")
            else:
                print("     -> Local GGUF LLM model file not found")
                local_llm = None
        except Exception as exc:
            print(f"     -> Local LLM load failed: {exc}")
            local_llm = None

    suggestion_service = SuggestionService(settings, local_llm_service=local_llm)
    if suggestion_service.configured:
        src = "Local GGUF LLM" if (local_llm and local_llm.available) else "GPT-4o"
        print(f"     -> Suggestion source: {src}")
    else:
        print("     -> No LLM configured; static fallback templates will be used")

    print(f"\nProcessing {len(REMARKS)} remarks...")
    print("-" * 70)

    results: list[dict] = []
    for i, remark in enumerate(REMARKS, start=1):
        preview = remark[:65] + "..." if len(remark) > 65 else remark
        print(f"  [{i:02d}/{len(REMARKS)}] {preview}")
        result = run_pipeline(
            remark, rule_engine, heuristic_filter, scorer,
            typing_assist, suggestion_service
        )
        results.append(result)
        print(f"         -> {result['classification']}  ({result['confidence']})  [{result['classified_by']}]")

    # Console summary
    print("\n" + "=" * 70)
    print("  RESULTS SUMMARY")
    print("=" * 70)
    for label in ["VALID", "NEEDS IMPROVEMENT", "INVALID"]:
        count = sum(1 for r in results if r["classification"] == label)
        pct = count / len(results) * 100
        print(f"  {label:22s}  {count:2d} / {len(results)}  ({pct:.0f}%)")

    output_path = PROJECT_ROOT / "CRM_Remark_Analysis_Report.xlsx"
    export_excel(results, output_path)
    print(f"\nDone! Open the file: {output_path}")


if __name__ == "__main__":
    main()
