import os
import sys
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.schemas import HealthResponse

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="ContractRiskAI: AI-Powered Contract Risk Identification, Classification and Explanation System",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    db_status = "unhealthy"
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    return HealthResponse(
        status="ok",
        database=db_status,
        version="1.0.0"
    )

# Include API Routers (we will modularize endpoints in backend/app/api)
from backend.app.api import contracts, analysis, clauses, risks, explanations

app.include_router(contracts.router, prefix="/api/contracts", tags=["Contracts"])
app.include_router(analysis.router, prefix="/api/contracts", tags=["Analysis"])
app.include_router(clauses.router, prefix="/api/clauses", tags=["Clauses"])
app.include_router(risks.router, prefix="/api/risks", tags=["Risks"])
app.include_router(explanations.router, prefix="/api/risks", tags=["Explanations"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host=settings.BACKEND_HOST, port=settings.BACKEND_PORT, reload=True)
