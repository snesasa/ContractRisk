import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Integer, Float, DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from backend.app.database.session import Base

def generate_uuid():
    return str(uuid.uuid4())

def utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    role = Column(String(50), default="user", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contracts = relationship("Contract", back_populates="user")

class Contract(Base):
    __tablename__ = "contracts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    original_filename = Column(String(255), nullable=False)
    stored_file_path = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)
    upload_timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    processing_status = Column(String(50), default="uploaded", nullable=False) # uploaded, processing, completed, failed
    total_pages = Column(Integer, default=0, nullable=False)
    analysis_status = Column(String(50), default="pending", nullable=False) # pending, analyzing, completed, failed

    user = relationship("User", back_populates="contracts")
    clauses = relationship("Clause", back_populates="contract", cascade="all, delete-orphan")
    risk_findings = relationship("RiskFinding", back_populates="contract", cascade="all, delete-orphan")
    analysis_runs = relationship("AnalysisRun", back_populates="contract", cascade="all, delete-orphan")
    scenarios = relationship("Scenario", back_populates="contract", cascade="all, delete-orphan")
    conflicts = relationship("ClauseConflict", back_populates="contract", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="contract", cascade="all, delete-orphan")

class Clause(Base):
    __tablename__ = "clauses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_number = Column(String(50), nullable=True)
    section_title = Column(String(255), nullable=True)
    page_number = Column(Integer, default=1, nullable=False)
    clause_text = Column(Text, nullable=False)
    start_offset = Column(Integer, nullable=True)
    end_offset = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract = relationship("Contract", back_populates="clauses")
    classification = relationship("Classification", back_populates="clause", uselist=False, cascade="all, delete-orphan")
    risk_findings = relationship("RiskFinding", back_populates="clause", cascade="all, delete-orphan")
    scenarios = relationship("Scenario", back_populates="clause", cascade="all, delete-orphan")

class Classification(Base):
    __tablename__ = "classifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    clause_id = Column(String(36), ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    predicted_category = Column(String(100), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    model_version = Column(String(100), nullable=False)
    classified_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    clause = relationship("Clause", back_populates="classification")

class RiskFinding(Base):
    __tablename__ = "risk_findings"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_id = Column(String(36), ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_title = Column(String(255), nullable=False)
    risk_category = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False, index=True) # low, medium, high, critical
    score = Column(Float, default=0.0, nullable=False)
    evidence = Column(Text, nullable=True)
    explanation = Column(Text, nullable=False)
    suggested_improvement = Column(Text, nullable=True)
    detection_method = Column(String(100), default="rule_based", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract = relationship("Contract", back_populates="risk_findings")
    clause = relationship("Clause", back_populates="risk_findings")
    explanations = relationship("Explanation", back_populates="finding", cascade="all, delete-orphan")
    scenarios = relationship("Scenario", back_populates="finding", cascade="all, delete-orphan")

class DatasetExample(Base):
    __tablename__ = "dataset_examples"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_record_id = Column(String(100), nullable=True, index=True)
    clause_text = Column(Text, nullable=False)
    category = Column(String(100), nullable=False, index=True)
    available_metadata = Column(JSON, nullable=True)

class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_id = Column(String(36), ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False, index=True)
    finding_id = Column(String(36), ForeignKey("risk_findings.id", ondelete="CASCADE"), nullable=True, index=True)
    scenario_text = Column(Text, nullable=False)
    model_version = Column(String(100), nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract = relationship("Contract", back_populates="scenarios")
    clause = relationship("Clause", back_populates="scenarios")
    finding = relationship("RiskFinding", back_populates="scenarios")

class ClauseConflict(Base):
    __tablename__ = "clause_conflicts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    clause_id_1 = Column(String(36), ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False)
    clause_id_2 = Column(String(36), ForeignKey("clauses.id", ondelete="CASCADE"), nullable=False)
    conflict_description = Column(Text, nullable=False)
    evidence = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract = relationship("Contract", back_populates="conflicts")

class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(50), nullable=False) # started, in_progress, completed, failed
    started_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    model_versions = Column(JSON, nullable=True)
    error_details = Column(Text, nullable=True)

    contract = relationship("Contract", back_populates="analysis_runs")

class Explanation(Base):
    __tablename__ = "explanations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    finding_id = Column(String(36), ForeignKey("risk_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    retrieved_example_ids = Column(JSON, nullable=True)
    explanation_text = Column(Text, nullable=False)
    model_version = Column(String(100), nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    finding = relationship("RiskFinding", back_populates="explanations")

class Report(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract = relationship("Contract", back_populates="reports")
