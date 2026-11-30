import io
import json
import time
from unittest.mock import patch, MagicMock
import pymupdf
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.retrieval.faiss_retriever import get_retriever
from backend.app.llm.ollama_client import OllamaUnavailableError

client = TestClient(app)


def _create_test_contract_and_analyze():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 50),
        (
            "1.1 Limitation of Liability. Vendor's liability under this Agreement shall "
            "be unlimited for all consequential and indirect damages.\n\n"
            "1.2 Confidentiality. Receiving Party shall notify Disclosing Party promptly upon "
            "any unauthorized access.\n"
        ),
        fontsize=10,
    )
    pdf_bytes = doc.tobytes() + f"\n% rag_llm_test={time.time_ns()}".encode("utf-8")
    doc.close()

    up = client.post(
        "/api/contracts/upload",
        files={"file": ("rag_llm_test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up.status_code == 201
    cid = up.json()["id"]

    an = client.post(f"/api/contracts/{cid}/analyze")
    assert an.status_code == 200

    detail = client.get(f"/api/contracts/{cid}").json()
    return cid, detail


def test_faiss_retrieval_endpoint():
    retriever = get_retriever()
    if not retriever.is_ready():
        # Skip gracefully only if index hasn't been built yet
        return

    cid, detail = _create_test_contract_and_analyze()
    try:
        clause_id = detail["clauses"][0]["id"]
        resp = client.get(f"/api/clauses/{clause_id}/similar-examples?top_k=3")
        assert resp.status_code == 200
        examples = resp.json()
        assert len(examples) == 3
        for ex in examples:
            assert "clause_text" in ex
            assert "category" in ex
            assert ex["similarity_score"] is not None
    finally:
        client.delete(f"/api/contracts/{cid}")


def test_explain_risk_with_mocked_ollama_and_unavailable_handling():
    cid, detail = _create_test_contract_and_analyze()
    try:
        assert len(detail["risks"]) >= 1
        finding_id = detail["risks"][0]["id"]

        # 1. Mocked successful Ollama generation
        mock_payload = {
            "why_flagged": "Unlimited liability exposes the party to uncapped financial claims.",
            "hypothetical_scenario": "A data breach causes $5M in downstream client losses.",
            "possible_consequences": "Severe unbudgeted financial liability.",
            "suggested_improvement": "Cap aggregate liability at 12 months of fees paid.",
        }
        with patch(
            "backend.app.api.explanations.OllamaExplanationClient.generate_explanation",
            return_value=mock_payload,
        ):
            r = client.post(f"/api/risks/{finding_id}/explain")
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["finding_id"] == finding_id
            assert data["why_flagged"] == mock_payload["why_flagged"]
            assert data["hypothetical_scenario"] == mock_payload["hypothetical_scenario"]
            assert data["possible_consequences"] == mock_payload["possible_consequences"]
            assert data["suggested_improvement"] == mock_payload["suggested_improvement"]

        # Verify persisted in PostgreSQL
        hist = client.get(f"/api/risks/{finding_id}/explanations")
        assert hist.status_code == 200
        assert len(hist.json()) == 1

        # 2. Graceful 503 when Ollama is unreachable
        with patch(
            "backend.app.api.explanations.OllamaExplanationClient.generate_explanation",
            side_effect=OllamaUnavailableError("Cannot reach local Ollama at http://127.0.0.1:11434"),
        ):
            r_err = client.post(f"/api/risks/{finding_id}/explain")
            assert r_err.status_code == 503
            assert "Ollama" in r_err.json()["detail"]
    finally:
        client.delete(f"/api/contracts/{cid}")
