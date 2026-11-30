import io
import time
import pymupdf
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.risk_engine.rules import RiskEngine

client = TestClient(app)


def test_risk_engine_detects_key_risks():
    engine = RiskEngine()

    # Uncapped liability
    f1 = engine.analyze("Vendor liability shall be unlimited for all consequential and indirect damages.")
    assert any(r["rule_id"] == "UNCAPPED_LIABILITY" and r["severity"] == "critical" for r in f1)

    # Capped liability should NOT trigger UNCAPPED_LIABILITY
    f1_safe = engine.analyze("Vendor's total liability shall be capped at the fees paid in the prior 12 months.")
    assert not any(r["rule_id"] == "UNCAPPED_LIABILITY" for r in f1_safe)

    # Broad indemnification
    f2 = engine.analyze("Company shall indemnify, defend, and hold harmless Client from any and all claims arising out of this Agreement.")
    assert any(r["rule_id"] == "BROAD_INDEMNIFICATION" and r["severity"] == "high" for r in f2)

    # Auto-renewal without opt-out
    f3 = engine.analyze("This Agreement shall automatically renew for successive one-year terms.")
    assert any(r["rule_id"] == "AUTO_RENEWAL_NO_OPTOUT" for r in f3)

    # Auto-renewal WITH 30 days notice should NOT trigger
    f3_safe = engine.analyze("This Agreement shall automatically renew unless either party gives 30 days prior written notice.")
    assert not any(r["rule_id"] == "AUTO_RENEWAL_NO_OPTOUT" for r in f3_safe)

    # Vague time expression
    f4 = engine.analyze("Vendor shall notify Client promptly of any breach.")
    assert any(r["rule_id"] == "VAGUE_TIME_EXPRESSION" and r["severity"] == "low" for r in f4)

    # Unrestricted discretion
    f5 = engine.analyze("Provider may terminate in its sole discretion without liability.")
    assert any(r["rule_id"] == "UNRESTRICTED_DISCRETION" and r["severity"] == "high" for r in f5)


def test_end_to_end_upload_and_analyze_pipeline():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 50),
        (
            "1.1 Confidentiality. Receiving Party shall notify Disclosing Party promptly upon "
            "any breach and keep all data confidential for an indefinite period.\n\n"
            "1.2 Liability. Vendor's liability under this Agreement shall be unlimited for all "
            "consequential and indirect damages.\n\n"
            "1.3 Indemnification. Vendor shall indemnify and hold harmless Client from any and "
            "all claims arising from this Agreement.\n\n"
            "1.4 Governing Law. This Agreement shall be governed by the laws of Delaware.\n"
        ),
        fontsize=10,
    )
    pdf_bytes = doc.tobytes() + f"\n% e2e_id={time.time_ns()}".encode("utf-8")
    doc.close()

    upload_resp = client.post(
        "/api/contracts/upload",
        files={"file": ("e2e_test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload_resp.status_code == 201
    cid = upload_resp.json()["id"]

    try:
        analyze_resp = client.post(f"/api/contracts/{cid}/analyze")
        assert analyze_resp.status_code == 200

        detail_resp = client.get(f"/api/contracts/{cid}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()

        assert detail["analysis_status"] == "completed"
        assert detail["total_clauses"] >= 3
        assert detail["total_risks"] >= 3
        assert detail["high_risk_count"] >= 1

        # Verify BERT classifications saved
        for cl in detail["clauses"]:
            assert cl["predicted_category"] is not None
            assert cl["confidence"] is not None

        # Verify dedicated /clauses and /risks routes
        clauses_resp = client.get(f"/api/contracts/{cid}/clauses")
        assert clauses_resp.status_code == 200
        assert len(clauses_resp.json()) == detail["total_clauses"]

        risks_resp = client.get(f"/api/contracts/{cid}/risks")
        assert risks_resp.status_code == 200
        assert len(risks_resp.json()) == detail["total_risks"]
    finally:
        client.delete(f"/api/contracts/{cid}")
