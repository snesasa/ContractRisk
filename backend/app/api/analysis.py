import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models import Contract, Clause, Classification, RiskFinding, AnalysisRun

logger = logging.getLogger(__name__)
router = APIRouter()


def _run_analysis(contract_id: str):
    """
    Background task: classify all clauses via BERT, then apply risk rules.
    """
    import os
    from backend.app.database.session import SessionLocal
    from ml.inference.classifier import get_classifier
    from backend.app.risk_engine.rules import RiskEngine
    from datetime import datetime, timezone

    db = SessionLocal()
    run_id = str(uuid.uuid4())

    try:
        contract = db.query(Contract).filter(Contract.id == contract_id).first()
        if not contract:
            return

        # Create analysis run record
        run = AnalysisRun(
            id=run_id,
            contract_id=contract_id,
            status="in_progress",
            model_versions={"bert": "distilbert-base-uncased-finetuned-v1"},
        )
        db.add(run)
        contract.analysis_status = "analyzing"
        db.commit()

        classifier = get_classifier()
        risk_engine = RiskEngine()

        clauses = db.query(Clause).filter(Clause.contract_id == contract_id).all()

        for clause in clauses:
            # --- BERT classification ---
            existing_cls = clause.classification
            if existing_cls is None:
                result = classifier.predict(clause.clause_text)
                cls_obj = Classification(
                    id=str(uuid.uuid4()),
                    clause_id=clause.id,
                    predicted_category=result["predicted_category"],
                    confidence=result["confidence"],
                    model_version="distilbert-base-uncased-finetuned-v1",
                )
                db.add(cls_obj)
                db.flush()
                predicted_category = result["predicted_category"]
                confidence = result["confidence"]
            else:
                predicted_category = existing_cls.predicted_category
                confidence = existing_cls.confidence

            # --- Risk detection ---
            # Remove old findings for this clause before re-analysis
            db.query(RiskFinding).filter(RiskFinding.clause_id == clause.id).delete()
            findings = risk_engine.analyze(
                clause_text=clause.clause_text,
                predicted_category=predicted_category,
                confidence=confidence,
            )
            for f in findings:
                rf = RiskFinding(
                    id=str(uuid.uuid4()),
                    contract_id=contract_id,
                    clause_id=clause.id,
                    risk_title=f["risk_title"],
                    risk_category=f["risk_category"],
                    severity=f["severity"],
                    score=f["score"],
                    evidence=f.get("evidence"),
                    explanation=f["explanation"],
                    suggested_improvement=f.get("suggested_improvement"),
                    detection_method="rule_based",
                )
                db.add(rf)

        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        contract.analysis_status = "completed"
        db.commit()
        logger.info("Analysis complete for contract %s", contract_id)

    except Exception as exc:
        logger.error("Analysis failed for contract %s: %s", contract_id, exc, exc_info=True)
        try:
            contract = db.query(Contract).filter(Contract.id == contract_id).first()
            if contract:
                contract.analysis_status = "failed"
            run_obj = db.query(AnalysisRun).filter(AnalysisRun.id == run_id).first()
            if run_obj:
                run_obj.status = "failed"
                run_obj.error_details = str(exc)
            db.commit()
        except Exception:
            pass
    finally:
        db.close()


@router.post("/{contract_id}/analyze")
def trigger_analysis(
    contract_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    if contract.processing_status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Contract extraction not complete yet (status: {contract.processing_status}). Wait for it to finish."
        )

    background_tasks.add_task(_run_analysis, contract_id=contract_id)
    contract.analysis_status = "analyzing"
    db.commit()
    return {"message": "Analysis initiated", "contract_id": contract_id, "status": "analyzing"}


@router.get("/{contract_id}/status")
def get_analysis_status(contract_id: str, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    clauses_count = len(contract.clauses)
    risks_count = len(contract.risk_findings)
    return {
        "contract_id": contract.id,
        "processing_status": contract.processing_status,
        "analysis_status": contract.analysis_status,
        "total_clauses": clauses_count,
        "total_risks": risks_count,
    }
