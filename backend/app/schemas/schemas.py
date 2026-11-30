from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

# Health
class HealthResponse(BaseModel):
    status: str
    database: str
    version: str

# Clause
class ClauseBase(BaseModel):
    clause_number: Optional[str] = None
    section_title: Optional[str] = None
    page_number: int = 1
    clause_text: str
    start_offset: Optional[int] = None
    end_offset: Optional[int] = None

class ClauseResponse(ClauseBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    created_at: datetime
    predicted_category: Optional[str] = None
    confidence: Optional[float] = None
    risk_severity: Optional[str] = None

# Classification
class ClassificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    clause_id: str
    predicted_category: str
    confidence: float
    model_version: str
    classified_at: datetime

# Risk Finding
class RiskFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    clause_id: str
    clause_number: Optional[str] = None
    clause_text: Optional[str] = None
    risk_title: str
    risk_category: str
    severity: str # low, medium, high, critical
    score: float
    evidence: Optional[str] = None
    explanation: str
    suggested_improvement: Optional[str] = None
    detection_method: str
    created_at: datetime

# Contract
class ContractSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    upload_timestamp: datetime
    processing_status: str
    total_pages: int
    analysis_status: str
    total_clauses: int = 0
    total_risks: int = 0
    high_risk_count: int = 0
    overall_risk_level: str = "low"

class ContractDetail(ContractSummary):
    clauses: List[ClauseResponse] = []
    risks: List[RiskFindingResponse] = []

# Explanation / Qwen3
class ExplainRequest(BaseModel):
    finding_id: str

class DatasetExampleItem(BaseModel):
    id: str
    source_record_id: Optional[str] = None
    clause_text: str
    category: str
    similarity_score: Optional[float] = None

class ExplanationResponse(BaseModel):
    id: str
    finding_id: str
    original_clause: str
    category: str
    severity: str
    why_flagged: str
    relevant_examples: List[DatasetExampleItem] = []
    hypothetical_scenario: str
    possible_consequences: str
    suggested_improvement: str
    important_limitation: str = "This analysis is informational only and does not constitute formal legal advice."
    model_version: str
    generated_at: datetime

# Scenarios
class ScenarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contract_id: str
    clause_id: str
    finding_id: Optional[str] = None
    scenario_text: str
    model_version: str
    generated_at: datetime
