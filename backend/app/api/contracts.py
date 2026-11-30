import os
import uuid
import shutil
import logging
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, Query, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from typing import List

from backend.app.database.session import get_db
from backend.app.schemas import ContractSummary, ContractDetail
from backend.app.models import Contract, Clause, Report
from backend.app.reporting.report_generator import build_json_report, generate_pdf_report
from backend.app.ingestion.pdf_extractor import (
    validate_pdf_bytes,
    compute_sha256,
    sanitize_filename,
    extract_text_from_pdf,
    PDFExtractionError,
)
from backend.app.preprocessing.clause_segmenter import segment_pages_into_clauses

logger = logging.getLogger(__name__)
router = APIRouter()

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "storage", "contracts")
os.makedirs(STORAGE_DIR, exist_ok=True)


def _make_contract_summary(c: Contract) -> ContractSummary:
    total_clauses = len(c.clauses)
    total_risks = len(c.risk_findings)
    high_risk_count = sum(1 for r in c.risk_findings if r.severity in ["high", "critical"])
    overall = "high" if high_risk_count > 0 else ("medium" if total_risks > 0 else "low")
    return ContractSummary(
        id=c.id,
        original_filename=c.original_filename,
        upload_timestamp=c.upload_timestamp,
        processing_status=c.processing_status,
        total_pages=c.total_pages,
        analysis_status=c.analysis_status,
        total_clauses=total_clauses,
        total_risks=total_risks,
        high_risk_count=high_risk_count,
        overall_risk_level=overall,
    )


def _run_extraction_and_persist(contract_id: str, stored_path: str):
    """
    Background task: extract text from the saved PDF, segment into clauses,
    and persist Clause records. Updates contract status when done.
    """
    from backend.app.database.session import SessionLocal

    db = SessionLocal()
    try:
        contract = db.query(Contract).filter(Contract.id == contract_id).first()
        if not contract:
            return
        contract.processing_status = "processing"
        db.commit()

        doc = extract_text_from_pdf(stored_path)
        contract.total_pages = doc.total_pages
        db.commit()

        segmented = segment_pages_into_clauses(doc.pages)
        for seg in segmented:
            cl = Clause(
                id=str(uuid.uuid4()),
                contract_id=contract_id,
                clause_number=seg.clause_number,
                section_title=seg.section_title,
                page_number=seg.page_number,
                clause_text=seg.clause_text,
                start_offset=seg.start_offset,
                end_offset=seg.end_offset,
            )
            db.add(cl)

        contract.processing_status = "completed"
        db.commit()
        logger.info("Extraction done: %d clauses for contract %s", len(segmented), contract_id)
    except Exception as exc:
        logger.error("Extraction failed for contract %s: %s", contract_id, exc)
        try:
            contract = db.query(Contract).filter(Contract.id == contract_id).first()
            if contract:
                contract.processing_status = "failed"
                db.commit()
        except Exception:
            pass
    finally:
        db.close()


@router.get("", response_model=List[ContractSummary])
def list_contracts(db: Session = Depends(get_db)):
    contracts = db.query(Contract).order_by(Contract.upload_timestamp.desc()).all()
    return [_make_contract_summary(c) for c in contracts]


@router.post("/upload", response_model=ContractSummary, status_code=status.HTTP_201_CREATED)
async def upload_contract(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Accept a PDF upload, validate it, persist it to disk, record it in DB,
    and kick off background text extraction + clause segmentation.
    """
    filename = file.filename or "contract.pdf"
    content = await file.read()

    # Validate
    try:
        validate_pdf_bytes(content, filename)
    except PDFExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_hash = compute_sha256(content)

    # Duplicate check
    existing = db.query(Contract).filter(Contract.file_hash == file_hash).first()
    if existing:
        return _make_contract_summary(existing)

    # Persist to disk
    contract_id = str(uuid.uuid4())
    safe_name = sanitize_filename(filename)
    stored_filename = f"{contract_id}_{safe_name}"
    stored_path = os.path.abspath(os.path.join(STORAGE_DIR, stored_filename))
    with open(stored_path, "wb") as f:
        f.write(content)

    # DB record
    contract = Contract(
        id=contract_id,
        original_filename=filename,
        stored_file_path=stored_path,
        file_hash=file_hash,
        processing_status="uploaded",
        analysis_status="pending",
        total_pages=0,
    )
    db.add(contract)
    db.commit()
    db.refresh(contract)

    # Kick off background extraction
    background_tasks.add_task(
        _run_extraction_and_persist,
        contract_id=contract_id,
        stored_path=stored_path,
    )

    return _make_contract_summary(contract)


@router.get("/{contract_id}", response_model=ContractDetail)
def get_contract(contract_id: str, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    total_clauses = len(contract.clauses)
    total_risks = len(contract.risk_findings)
    high_risk_count = sum(1 for r in contract.risk_findings if r.severity in ["high", "critical"])
    overall = "high" if high_risk_count > 0 else ("medium" if total_risks > 0 else "low")

    clauses_data = []
    for cl in contract.clauses:
        pred_cat = cl.classification.predicted_category if cl.classification else None
        conf = cl.classification.confidence if cl.classification else None
        risk_sev = cl.risk_findings[0].severity if cl.risk_findings else None
        clauses_data.append({
            "id": cl.id,
            "contract_id": cl.contract_id,
            "clause_number": cl.clause_number,
            "section_title": cl.section_title,
            "page_number": cl.page_number,
            "clause_text": cl.clause_text,
            "start_offset": cl.start_offset,
            "end_offset": cl.end_offset,
            "created_at": cl.created_at,
            "predicted_category": pred_cat,
            "confidence": conf,
            "risk_severity": risk_sev,
        })

    risks_data = []
    for rf in contract.risk_findings:
        risks_data.append({
            "id": rf.id,
            "contract_id": rf.contract_id,
            "clause_id": rf.clause_id,
            "clause_number": rf.clause.clause_number if rf.clause else None,
            "clause_text": rf.clause.clause_text if rf.clause else None,
            "risk_title": rf.risk_title,
            "risk_category": rf.risk_category,
            "severity": rf.severity,
            "score": rf.score,
            "evidence": rf.evidence,
            "explanation": rf.explanation,
            "suggested_improvement": rf.suggested_improvement,
            "detection_method": rf.detection_method,
            "created_at": rf.created_at,
        })

    return ContractDetail(
        id=contract.id,
        original_filename=contract.original_filename,
        upload_timestamp=contract.upload_timestamp,
        processing_status=contract.processing_status,
        total_pages=contract.total_pages,
        analysis_status=contract.analysis_status,
        total_clauses=total_clauses,
        total_risks=total_risks,
        high_risk_count=high_risk_count,
        overall_risk_level=overall,
        clauses=clauses_data,
        risks=risks_data,
    )


@router.get("/{contract_id}/clauses")
def list_contract_clauses(contract_id: str, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    results = []
    for cl in contract.clauses:
        results.append({
            "id": cl.id,
            "contract_id": cl.contract_id,
            "clause_number": cl.clause_number,
            "section_title": cl.section_title,
            "page_number": cl.page_number,
            "clause_text": cl.clause_text,
            "start_offset": cl.start_offset,
            "end_offset": cl.end_offset,
            "created_at": cl.created_at,
            "predicted_category": cl.classification.predicted_category if cl.classification else None,
            "confidence": cl.classification.confidence if cl.classification else None,
            "risk_severity": cl.risk_findings[0].severity if cl.risk_findings else None,
        })
    return results


@router.get("/{contract_id}/risks")
def list_contract_risks(contract_id: str, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    results = []
    for rf in contract.risk_findings:
        results.append({
            "id": rf.id,
            "contract_id": rf.contract_id,
            "clause_id": rf.clause_id,
            "clause_number": rf.clause.clause_number if rf.clause else None,
            "clause_text": rf.clause.clause_text if rf.clause else None,
            "risk_title": rf.risk_title,
            "risk_category": rf.risk_category,
            "severity": rf.severity,
            "score": rf.score,
            "evidence": rf.evidence,
            "explanation": rf.explanation,
            "suggested_improvement": rf.suggested_improvement,
            "detection_method": rf.detection_method,
            "created_at": rf.created_at,
        })
    return results


@router.get("/{contract_id}/export")
def export_contract_report(
    contract_id: str,
    format: str = Query("pdf", pattern="^(pdf|json)$"),
    db: Session = Depends(get_db),
):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    base_name = os.path.splitext(sanitize_filename(contract.original_filename))[0]

    if format == "json":
        payload = build_json_report(contract)
        return JSONResponse(
            content=payload,
            headers={
                "Content-Disposition": f'attachment; filename="{base_name}_risk_report.json"'
            },
        )

    reports_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "storage", "reports")
    )
    os.makedirs(reports_dir, exist_ok=True)
    report_id = str(uuid.uuid4())
    pdf_path = os.path.join(reports_dir, f"{contract.id}_{report_id}.pdf")
    generate_pdf_report(contract, pdf_path)

    report_row = Report(
        id=report_id,
        contract_id=contract.id,
        file_path=pdf_path,
    )
    db.add(report_row)
    db.commit()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"{base_name}_risk_report.pdf",
    )


@router.delete("/{contract_id}")
def delete_contract(contract_id: str, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    # Remove stored file
    try:
        if contract.stored_file_path and os.path.exists(contract.stored_file_path):
            os.remove(contract.stored_file_path)
    except Exception as e:
        logger.warning("Could not delete file: %s", e)
    db.delete(contract)
    db.commit()
    return {"message": "Contract deleted successfully", "contract_id": contract_id}
