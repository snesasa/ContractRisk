from backend.app.database.session import Base
from backend.app.models.models import (
    User,
    Contract,
    Clause,
    Classification,
    RiskFinding,
    DatasetExample,
    Scenario,
    ClauseConflict,
    AnalysisRun,
    Explanation,
    Report
)

# Export Base and metadata for Alembic
metadata = Base.metadata
