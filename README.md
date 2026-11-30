# ContractRiskAI

**ContractRiskAI** is a local, end-to-end AI-powered contract risk identification, classification, and explanation system. It combines PDF ingestion, clause segmentation, a fine-tuned DistilBERT clause classifier (41 legal categories), deterministic risk detection rules, PostgreSQL persistence, FAISS semantic retrieval over 9,447 legal clauses, and local LLM explanations via Ollama.

> **Disclaimer:** *ContractRiskAI is for informational purposes only and does not constitute formal legal advice.*

---

## Architecture

1. **PDF Ingestion & Clause Segmentation** (`backend/app/ingestion/pdf_extractor.py`, `backend/app/preprocessing/clause_segmenter.py`)
   - Validates PDF structure, computes SHA-256 hash for deduplication, extracts page-numbered text via PyMuPDF (with optional Tesseract OCR fallback), and segments text into numbered/sectioned clauses.
2. **BERT Clause Classification** (`ml/inference/classifier.py`)
   - Fine-tuned `distilbert-base-uncased` classifier trained on 9,447 clauses across 41 legal categories (`ml/models/bert_contract_classifier/`).
   - Held-out test metrics: **74.07% Accuracy**, **0.5913 Macro F1**, **0.7305 Weighted F1**.
3. **Rule-Based Risk Engine** (`backend/app/risk_engine/rules.py`)
   - Detects uncapped/unlimited liability, overly broad indemnification, automatic renewal without opt-out notice, missing termination notice periods, indefinite confidentiality survival, unrestricted discretion, vague timing expressions, and ambiguous payment terms.
4. **FAISS Semantic Retrieval** (`backend/app/retrieval/faiss_retriever.py`)
   - Embeds all 9,447 `dataset_examples` clauses using `all-MiniLM-L6-v2` into a persistent `IndexFlatIP` FAISS index (`knowledge_base/faiss_index/legal_clauses.index`).
5. **Local LLM Explanations (Ollama)** (`backend/app/llm/ollama_client.py`)
   - Sends the clause, BERT category, rule evidence, and top-3 FAISS-retrieved dataset clauses to local Ollama (`qwen2.5:1.5b` at `http://127.0.0.1:11434`) for structured explanations, dispute scenarios, consequences, and suggested redlines.
6. **Frontend** (`frontend/`)
   - React + Vite + Tailwind CSS UI with drag-and-drop PDF upload, live extraction/analysis polling, clause & risk tabs, history view, and explanation modal.

---

## Prerequisites & Startup

### 1. Start Local PostgreSQL (Port 5433)
```powershell
& "D:\installedapps\PostgreSQL\18\bin\postgres.exe" -D "D:\NLP NEW\storage\pgdata"
```

### 2. Start Local Ollama & Pull Model
```powershell
ollama pull qwen2.5:1.5b
ollama serve
```

### 3. Build FAISS Index (one-time, if not already built)
```powershell
python scripts/build_faiss_index.py
```

### 4. Start FastAPI Backend
```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs available at `http://127.0.0.1:8000/docs`.

### 5. Start React Frontend
```powershell
cd frontend
npm run dev
```

---

## Running Tests

```powershell
python -m pytest backend/tests/ -v
```

---

## Updated UI Labels

- "Explore with Qwen3 →" has been renamed to **"Explain Risk →"**.
- "BERT Category:" is now displayed as **"Clause Category:"**.
- The label for the FAISS retrieval section has been simplified to **"Dataset Clauses"**.

These changes make the interface more approachable for non‑technical users.

## Export Report Feature

A new endpoint has been added to download analysis reports:

```
GET /api/contracts/{contract_id}/export?format=pdf|json
```

- **PDF** format generates a printable report using `backend/app/reporting/report_generator.py`.
- **JSON** format returns the raw report data.
- The UI now includes a **Download Report** button on the results page, allowing users to retrieve the report in either format.

Make sure the `storage/reports/` directory exists (it is ignored via `.gitignore`).
