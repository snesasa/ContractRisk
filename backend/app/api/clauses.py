from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from backend.app.database.session import get_db
from backend.app.schemas import ClauseResponse, DatasetExampleItem
from backend.app.models import Clause
from backend.app.retrieval.faiss_retriever import get_retriever

router = APIRouter()


@router.get("/{clause_id}", response_model=ClauseResponse)
def get_clause(clause_id: str, db: Session = Depends(get_db)):
    clause = db.query(Clause).filter(Clause.id == clause_id).first()
    if not clause:
        raise HTTPException(status_code=404, detail="Clause not found")

    pred_cat = clause.classification.predicted_category if clause.classification else None
    conf = clause.classification.confidence if clause.classification else None
    risk_sev = clause.risk_findings[0].severity if clause.risk_findings else None

    return ClauseResponse(
        id=clause.id,
        contract_id=clause.contract_id,
        clause_number=clause.clause_number,
        section_title=clause.section_title,
        page_number=clause.page_number,
        clause_text=clause.clause_text,
        start_offset=clause.start_offset,
        end_offset=clause.end_offset,
        created_at=clause.created_at,
        predicted_category=pred_cat,
        confidence=conf,
        risk_severity=risk_sev,
    )


@router.get("/{clause_id}/similar-examples", response_model=List[DatasetExampleItem])
def get_similar_examples(
    clause_id: str,
    top_k: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    clause = db.query(Clause).filter(Clause.id == clause_id).first()
    if not clause:
        raise HTTPException(status_code=404, detail="Clause not found")

    retriever = get_retriever()
    matches = retriever.search(clause.clause_text, top_k=top_k)
    return [DatasetExampleItem(**m) for m in matches]
