import os
import io
import time
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")
os.makedirs(FIXTURES_DIR, exist_ok=True)
SAMPLE_PDF_PATH = os.path.join(FIXTURES_DIR, "sample_contract.pdf")


def _build_sample_pdf_bytes(num_pages: int = 2) -> bytes:
    """Create a valid multi-page sample contract PDF in memory using PyMuPDF."""
    doc = pymupdf.open()

    page1 = doc.new_page()
    page1_text = (
        "MASTER SERVICES AGREEMENT\n\n"
        "ARTICLE 1: CONFIDENTIALITY\n"
        "1.1 Confidential Information. Receiving Party shall keep all proprietary data "
        "strictly confidential and shall notify Disclosing Party promptly upon any "
        "unauthorized disclosure.\n\n"
        "1.2 Duration. The obligations under this Section shall survive termination "
        "for an indefinite period without limitation.\n\n"
        "ARTICLE 2: INDEMNIFICATION AND LIABILITY\n"
        "2.1 Indemnification. Vendor agrees to indemnify, defend, and hold harmless "
        "Client from any and all claims, damages, and liabilities arising out of Vendor's "
        "performance under this Agreement.\n"
    )
    page1.insert_text((50, 50), page1_text, fontsize=10)

    if num_pages >= 2:
        page2 = doc.new_page()
        page2_text = (
            "2.2 Limitation of Liability. Vendor's liability under this Agreement shall "
            "be unlimited for all damages, including consequential and indirect damages.\n\n"
            "ARTICLE 3: TERM AND TERMINATION\n"
            "3.1 Automatic Renewal. This Agreement shall automatically renew for successive "
            "one-year terms unless terminated in writing by either party.\n\n"
            "3.2 Governing Law. This Agreement shall be governed by the laws of the State "
            "of Delaware without regard to conflict of law principles.\n"
        )
        page2.insert_text((50, 50), page2_text, fontsize=10)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture(scope="module", autouse=True)
def ensure_sample_fixture():
    pdf_bytes = _build_sample_pdf_bytes(num_pages=2)
    with open(SAMPLE_PDF_PATH, "wb") as f:
        f.write(pdf_bytes)
    yield


def test_upload_valid_multipage_pdf():
    pdf_bytes = _build_sample_pdf_bytes(num_pages=2)
    # Append unique comment so hash doesn't collide with other runs
    unique_pdf = pdf_bytes + f"\n% test_id={time.time_ns()}".encode("utf-8")

    response = client.post(
        "/api/contracts/upload",
        files={"file": ("test_msa.pdf", io.BytesIO(unique_pdf), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    contract_id = data["id"]

    try:
        assert data["original_filename"] == "test_msa.pdf"

        # FastAPI TestClient executes BackgroundTasks synchronously before returning,
        # so extraction should already be completed.
        detail_resp = client.get(f"/api/contracts/{contract_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert detail["processing_status"] == "completed"
        assert detail["total_pages"] == 2
        assert detail["total_clauses"] >= 4

        pages_seen = {c["page_number"] for c in detail["clauses"]}
        assert 1 in pages_seen
        assert 2 in pages_seen
    finally:
        client.delete(f"/api/contracts/{contract_id}")


def test_upload_duplicate_pdf_returns_existing():
    pdf_bytes = _build_sample_pdf_bytes(num_pages=1)
    unique_pdf = pdf_bytes + f"\n% dup_id={time.time_ns()}".encode("utf-8")

    r1 = client.post(
        "/api/contracts/upload",
        files={"file": ("dup_contract.pdf", io.BytesIO(unique_pdf), "application/pdf")},
    )
    assert r1.status_code == 201
    cid = r1.json()["id"]

    try:
        r2 = client.post(
            "/api/contracts/upload",
            files={"file": ("dup_contract_copy.pdf", io.BytesIO(unique_pdf), "application/pdf")},
        )
        assert r2.status_code == 201
        assert r2.json()["id"] == cid
    finally:
        client.delete(f"/api/contracts/{cid}")


def test_upload_non_pdf_rejected():
    response = client.post(
        "/api/contracts/upload",
        files={"file": ("notes.txt", io.BytesIO(b"hello world"), "text/plain")},
    )
    assert response.status_code == 400
    assert "Invalid file type" in response.json()["detail"]


def test_upload_fake_pdf_header_rejected():
    response = client.post(
        "/api/contracts/upload",
        files={"file": ("fake.pdf", io.BytesIO(b"NOT_A_PDF_CONTENT"), "application/pdf")},
    )
    assert response.status_code == 400
    assert "header" in response.json()["detail"].lower()


def test_upload_empty_file_rejected():
    response = client.post(
        "/api/contracts/upload",
        files={"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")},
    )
    assert response.status_code == 400


def test_upload_corrupted_pdf_marks_failed():
    corrupted = b"%PDF-1.4\n%corrupted_bytes_" + str(time.time_ns()).encode("utf-8")
    response = client.post(
        "/api/contracts/upload",
        files={"file": ("corrupted.pdf", io.BytesIO(corrupted), "application/pdf")},
    )
    assert response.status_code == 201
    cid = response.json()["id"]
    try:
        detail = client.get(f"/api/contracts/{cid}").json()
        assert detail["processing_status"] == "failed"
    finally:
        client.delete(f"/api/contracts/{cid}")
