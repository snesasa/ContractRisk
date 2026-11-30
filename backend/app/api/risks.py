from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from backend.app.database.session import get_db
from backend.app.schemas import RiskFindingResponse
from backend.app.models import RiskFinding

router = APIRouter()

@router.get("/{finding_id}", response_model=RiskFindingResponse)
def get_risk_finding(finding_id: str, db: Session = Depends(get_db)):
    rf = db.query(RiskFinding).filter(RiskFinding.id == finding_id).first()
    if not rf:
        raise HTTPException(status_code=404, detail="Risk finding not found")
    
    return RiskFindingResponse(
        id=rf.id,
        contract_id=rf.contract_id,
        clause_id=rf.clause_id,
        clause_number=rf.clause.clause_number if rf.clause else None,
        clause_text=rf.clause.clause_text if rf.clause else None,
        risk_title=rf.risk_title,
        risk_category=rf.risk_category,
        severity=rf.severity,
        score=rf.score,
        evidence=rf.evidence,
        explanation=rf.explanation,
        suggested_improvement=rf.suggested_improvement,
        detection_method=rf.detection_method,
        created_at=rf.created_at
    )
