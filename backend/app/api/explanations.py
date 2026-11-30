import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from backend.app.database.session import get_db
from backend.app.schemas import ExplanationResponse, DatasetExampleItem
from backend.app.models import RiskFinding, Explanation, Scenario
from backend.app.retrieval.faiss_retriever import get_retriever
from backend.app.llm.ollama_client import OllamaExplanationClient, OllamaUnavailableError
from backend.app.core.config import settings

router = APIRouter()


@router.post("/{finding_id}/explain", response_model=ExplanationResponse)
def explain_risk(finding_id: str, db: Session = Depends(get_db)):
    rf = db.query(RiskFinding).filter(RiskFinding.id == finding_id).first()
    if not rf:
        raise HTTPException(status_code=404, detail="Risk finding not found")

    clause_text = rf.clause.clause_text if rf.clause else ""
    category = (
        rf.clause.classification.predicted_category
        if rf.clause and rf.clause.classification
        else rf.risk_category
    )

    # Retrieve similar legal clauses via FAISS
    retriever = get_retriever()
    similar_raw = retriever.search(clause_text, top_k=3)
    similar_items = [DatasetExampleItem(**m) for m in similar_raw]
    retrieved_ids = [m["id"] for m in similar_raw]

    # Generate explanation via local Ollama (Qwen)
    client = OllamaExplanationClient()
    try:
        generated = client.generate_explanation(
            clause_text=clause_text,
            category=category,
            risk_title=rf.risk_title,
            severity=rf.severity,
            evidence=rf.evidence,
            rule_explanation=rf.explanation,
            similar_examples=similar_raw,
        )
    except OllamaUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    # Persist structured Explanation & Scenario in PostgreSQL
    structured_payload = json.dumps(generated, ensure_ascii=False)
    exp = Explanation(
        id=str(uuid.uuid4()),
        finding_id=rf.id,
        retrieved_example_ids=retrieved_ids,
        explanation_text=structured_payload,
        model_version=settings.OLLAMA_MODEL,
    )
    db.add(exp)

    if generated.get("hypothetical_scenario"):
        scen = Scenario(
            id=str(uuid.uuid4()),
            contract_id=rf.contract_id,
            clause_id=rf.clause_id,
            finding_id=rf.id,
            scenario_text=generated["hypothetical_scenario"],
            model_version=settings.OLLAMA_MODEL,
        )
        db.add(scen)

    db.commit()
    db.refresh(exp)

    return ExplanationResponse(
        id=exp.id,
        finding_id=rf.id,
        original_clause=clause_text,
        category=category,
        severity=rf.severity,
        why_flagged=generated["why_flagged"],
        relevant_examples=similar_items,
        hypothetical_scenario=generated["hypothetical_scenario"],
        possible_consequences=generated["possible_consequences"],
        suggested_improvement=generated["suggested_improvement"],
        model_version=exp.model_version,
        generated_at=exp.generated_at,
    )


@router.get("/{finding_id}/explanations", response_model=List[ExplanationResponse])
def get_explanations(finding_id: str, db: Session = Depends(get_db)):
    exps = (
        db.query(Explanation)
        .filter(Explanation.finding_id == finding_id)
        .order_by(Explanation.generated_at.desc())
        .all()
    )
    results = []
    for exp in exps:
        parsed = {}
        try:
            parsed = json.loads(exp.explanation_text)
        except Exception:
            parsed = {"why_flagged": exp.explanation_text}

        results.append(ExplanationResponse(
            id=exp.id,
            finding_id=exp.finding_id,
            original_clause=exp.finding.clause.clause_text if exp.finding and exp.finding.clause else "",
            category=exp.finding.risk_category if exp.finding else "",
            severity=exp.finding.severity if exp.finding else "",
            why_flagged=parsed.get("why_flagged", exp.explanation_text),
            relevant_examples=[],
            hypothetical_scenario=parsed.get("hypothetical_scenario", ""),
            possible_consequences=parsed.get("possible_consequences", ""),
            suggested_improvement=parsed.get("suggested_improvement", ""),
            model_version=exp.model_version,
            generated_at=exp.generated_at,
        ))
    return results
