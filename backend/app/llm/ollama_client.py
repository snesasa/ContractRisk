import json
import re
import logging
from typing import List, Dict, Any, Optional
import urllib.request
import urllib.error

from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class OllamaUnavailableError(Exception):
    """Raised when local Ollama server is unreachable or returns an error."""
    pass


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """Best-effort extraction of a JSON object from LLM text output."""
    text = (raw_text or "").strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return None


class OllamaExplanationClient:
    """
    Client for local Ollama LLM inference (e.g. qwen2.5:1.5b).
    Generates structured legal risk explanations grounded in BERT classification,
    rule evidence, and FAISS-retrieved reference clauses.
    """

    def __init__(
        self,
        base_url: str = settings.OLLAMA_BASE_URL,
        model: str = settings.OLLAMA_MODEL,
        timeout: int = 90,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _build_prompt(
        self,
        clause_text: str,
        category: str,
        risk_title: str,
        severity: str,
        evidence: Optional[str],
        rule_explanation: str,
        similar_examples: List[Dict[str, Any]],
    ) -> str:
        examples_block = ""
        if similar_examples:
            lines = []
            for i, ex in enumerate(similar_examples[:3], start=1):
                snippet = ex["clause_text"][:260].replace("\n", " ")
                lines.append(f"  {i}. [{ex['category']}] {snippet}")
            examples_block = "\nReference clauses from dataset:\n" + "\n".join(lines)

        return (
            "You are a contract risk assistant. Analyze the contract clause below and respond "
            "ONLY with a valid JSON object containing these exact 4 string keys:\n"
            '  "why_flagged": clear explanation of why this clause is risky,\n'
            '  "hypothetical_scenario": realistic business/dispute scenario showing how this risk plays out,\n'
            '  "possible_consequences": concrete financial, operational, or legal consequences,\n'
            '  "suggested_improvement": specific redline/revision recommendation.\n\n'
            f"Clause Category (BERT): {category}\n"
            f"Flagged Risk: {risk_title} (Severity: {severity})\n"
            f"Matched Evidence: {evidence or 'N/A'}\n"
            f"Rule Context: {rule_explanation}\n"
            f"Original Clause:\n{clause_text}\n"
            f"{examples_block}\n\n"
            "Return JSON only. Do not include markdown fences or extra commentary."
        )

    def generate_explanation(
        self,
        clause_text: str,
        category: str,
        risk_title: str,
        severity: str,
        evidence: Optional[str],
        rule_explanation: str,
        similar_examples: List[Dict[str, Any]],
    ) -> Dict[str, str]:
        prompt = self._build_prompt(
            clause_text=clause_text,
            category=category,
            risk_title=risk_title,
            severity=severity,
            evidence=evidence,
            rule_explanation=rule_explanation,
            similar_examples=similar_examples,
        )

        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.2,
                "num_predict": 450,
            },
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise OllamaUnavailableError(
                f"Ollama returned HTTP {exc.code} for model '{self.model}': {detail}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise OllamaUnavailableError(
                f"Cannot reach local Ollama at {self.base_url} ({exc}). "
                f"Start Ollama ('ollama serve') and ensure '{self.model}' is pulled."
            ) from exc

        raw_response = body.get("response", "")
        parsed = _extract_json_object(raw_response)

        if not parsed:
            return {
                "why_flagged": raw_response.strip() or rule_explanation,
                "hypothetical_scenario": "A dispute arises over interpretation of the flagged language.",
                "possible_consequences": "Potential unbudgeted financial or operational exposure.",
                "suggested_improvement": "Revise the clause with explicit caps, timelines, and mutual obligations.",
            }

        return {
            "why_flagged": str(parsed.get("why_flagged") or rule_explanation),
            "hypothetical_scenario": str(parsed.get("hypothetical_scenario") or ""),
            "possible_consequences": str(parsed.get("possible_consequences") or ""),
            "suggested_improvement": str(parsed.get("suggested_improvement") or ""),
        }
