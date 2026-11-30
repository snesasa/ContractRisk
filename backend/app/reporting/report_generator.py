import os
import textwrap
from datetime import datetime, timezone
from typing import Dict, Any
import pymupdf

from backend.app.models import Contract

DISCLAIMER = "Informational only, not formal legal advice."


def build_json_report(contract: Contract) -> Dict[str, Any]:
    """Build a structured JSON-serializable risk report for a contract."""
    total_clauses = len(contract.clauses)
    total_risks = len(contract.risk_findings)
    high_risk_count = sum(1 for r in contract.risk_findings if r.severity in ["high", "critical"])
    overall = "high" if high_risk_count > 0 else ("medium" if total_risks > 0 else "low")

    return {
        "report_generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": DISCLAIMER,
        "contract": {
            "id": contract.id,
            "filename": contract.original_filename,
            "upload_timestamp": contract.upload_timestamp.isoformat() if contract.upload_timestamp else None,
            "total_pages": contract.total_pages,
            "analysis_status": contract.analysis_status,
            "overall_risk_level": overall,
            "total_clauses": total_clauses,
            "total_risks": total_risks,
            "high_risk_count": high_risk_count,
        },
        "risk_findings": [
            {
                "id": rf.id,
                "clause_number": rf.clause.clause_number if rf.clause else None,
                "page_number": rf.clause.page_number if rf.clause else None,
                "risk_title": rf.risk_title,
                "risk_category": rf.risk_category,
                "severity": rf.severity,
                "score": rf.score,
                "evidence": rf.evidence,
                "explanation": rf.explanation,
                "suggested_improvement": rf.suggested_improvement,
                "clause_text": rf.clause.clause_text if rf.clause else None,
            }
            for rf in contract.risk_findings
        ],
        "clauses": [
            {
                "id": cl.id,
                "clause_number": cl.clause_number,
                "section_title": cl.section_title,
                "page_number": cl.page_number,
                "predicted_category": cl.classification.predicted_category if cl.classification else None,
                "confidence": cl.classification.confidence if cl.classification else None,
                "clause_text": cl.clause_text,
            }
            for cl in contract.clauses
        ],
    }


def generate_pdf_report(contract: Contract, output_path: str) -> str:
    """Generate a clean multi-page PDF contract risk report using PyMuPDF."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    report_data = build_json_report(contract)
    summary = report_data["contract"]

    doc = pymupdf.open()
    page_w, page_h = 595, 842  # A4
    margin = 48
    max_w = page_w - 2 * margin
    y = margin

    page = doc.new_page(width=page_w, height=page_h)

    def ensure_space(needed: float):
        nonlocal page, y
        if y + needed > page_h - margin:
            page = doc.new_page(width=page_w, height=page_h)
            y = margin

    def write_wrapped(text: str, fontsize: float = 10, color=(0.15, 0.2, 0.25), bold: bool = False, line_gap: float = 14):
        nonlocal y
        fontname = "helv" if not bold else "hebo"
        chars_per_line = max(40, int(max_w / (fontsize * 0.52)))
        for paragraph in (text or "").splitlines() or [""]:
            wrapped = textwrap.wrap(paragraph, width=chars_per_line) or [""]
            for line in wrapped:
                ensure_space(line_gap + 4)
                page.insert_text((margin, y), line, fontsize=fontsize, fontname=fontname, color=color)
                y += line_gap

    # Header
    write_wrapped("ContractRiskAI — Contract Risk Report", fontsize=16, color=(0.04, 0.1, 0.18), bold=True, line_gap=22)
    write_wrapped(f"Document: {summary['filename']}", fontsize=11, bold=True, line_gap=16)
    write_wrapped(
        f"Pages: {summary['total_pages']}   |   Clauses: {summary['total_clauses']}   |   "
        f"Risks Found: {summary['total_risks']}   |   Overall Risk: {summary['overall_risk_level'].upper()}",
        fontsize=9.5,
        color=(0.3, 0.38, 0.48),
        line_gap=16,
    )
    write_wrapped(f"Disclaimer: {DISCLAIMER}", fontsize=8.5, color=(0.5, 0.4, 0.2), line_gap=18)

    y += 6
    page.draw_line((margin, y), (page_w - margin, y), color=(0.85, 0.87, 0.9), width=0.8)
    y += 16

    # Findings Section
    write_wrapped("Identified Risk Findings", fontsize=13, color=(0.04, 0.1, 0.18), bold=True, line_gap=20)
    findings = report_data["risk_findings"]
    if not findings:
        write_wrapped("No risk rules were triggered for the extracted clauses.", fontsize=10, line_gap=16)
    else:
        for idx, rf in enumerate(findings, start=1):
            ensure_space(70)
            clause_ref = f"Clause {rf['clause_number']}" if rf.get("clause_number") else f"Finding #{idx}"
            write_wrapped(
                f"{idx}. [{rf['severity'].upper()}] {rf['risk_title']} ({clause_ref} • {rf['risk_category']})",
                fontsize=10.5,
                color=(0.04, 0.1, 0.18),
                bold=True,
                line_gap=15,
            )
            if rf.get("evidence"):
                write_wrapped(f"Evidence: \"{rf['evidence']}\"", fontsize=9.5, color=(0.65, 0.15, 0.15), line_gap=13)
            write_wrapped(f"Reason: {rf['explanation']}", fontsize=9.5, line_gap=13)
            if rf.get("suggested_improvement"):
                write_wrapped(f"Suggested Revision: {rf['suggested_improvement']}", fontsize=9.5, color=(0.1, 0.35, 0.2), line_gap=13)
            if rf.get("clause_text"):
                snippet = rf["clause_text"][:450] + ("..." if len(rf["clause_text"]) > 450 else "")
                write_wrapped(f"Clause Text: {snippet}", fontsize=8.5, color=(0.35, 0.42, 0.5), line_gap=12)
            y += 8

    doc.save(output_path)
    doc.close()
    return output_path
