import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    PROJECT_NAME: str = "ContractRiskAI"
    API_V1_PREFIX: str = "/api"
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://postgres@127.0.0.1:5433/contractriskai"

    # Storage
    STORAGE_CONTRACTS_DIR: str = "storage/contracts"
    STORAGE_REPORTS_DIR: str = "storage/reports"

    # ML
    BERT_MODEL_DIR: str = "ml/models/bert_contract_classifier"
    BERT_BASE_MODEL: str = "distilbert-base-uncased"
    MAX_SEQ_LENGTH: int = 256
    NUM_CLASSES: int = 41

    # RAG / Retrieval
    FAISS_INDEX_PATH: str = "knowledge_base/faiss_index/legal_clauses.index"
    METADATA_PATH: str = "knowledge_base/metadata/clauses_metadata.json"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"

    # Local LLM
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"

settings = Settings()
