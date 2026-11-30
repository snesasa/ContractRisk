import re
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass(frozen=True)
class RiskRule:
    rule_id: str
    title: str
    risk_category: str
    severity: str  # low, medium, high, critical
    score: float
    pattern: re.Pattern
    explanation: str
    suggested_improvement: str
    required_categories: Optional[tuple] = None  # If set, only fire or boost when category matches
    negative_pattern: Optional[re.Pattern] = None  # If matched, rule does NOT fire


# Rule-based risk detectors grounded in standard legal risk patterns
RISK_RULES: List[RiskRule] = [
    RiskRule(
        rule_id="UNCAPPED_LIABILITY",
        title="Uncapped or Unlimited Liability",
        risk_category="Limitation of Liability",
        severity="critical",
        score=0.95,
        pattern=re.compile(
            r"\b(unlimited\s+liability|liability\s+(?:shall\s+)?be\s+unlimited|"
            r"all\s+(?:direct,\s+indirect,\s+consequential|consequential\s+and\s+indirect)\s+damages|"
            r"no\s+cap\s+on\s+liability|without\s+(?:any\s+)?limitation\s+of\s+liability)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(capped\s+at|shall\s+not\s+exceed|limited\s+to\s+the\s+fees)\b",
            re.IGNORECASE,
        ),
        explanation=(
            "The clause exposes a party to unlimited financial liability or consequential/indirect damages "
            "without a monetary cap, creating severe financial exposure."
        ),
        suggested_improvement=(
            "Introduce a mutual liability cap (e.g., total fees paid in the preceding 12 months) and "
            "explicitly exclude indirect, incidental, and consequential damages."
        ),
    ),
    RiskRule(
        rule_id="BROAD_INDEMNIFICATION",
        title="Overly Broad Indemnification Obligation",
        risk_category="Indemnification",
        severity="high",
        score=0.85,
        pattern=re.compile(
            r"\b(indemnify(?:,\s*defend,)?\s+(?:and\s+)?hold\s+harmless\b.{0,120}\bany\s+and\s+all\s+claims|"
            r"any\s+and\s+all\s+(?:claims|losses|damages|liabilities)\s+arising\s+(?:out\s+of|from))\b",
            re.IGNORECASE,
        ),
        explanation=(
            "Broad 'any and all claims' indemnification language may require covering third-party or "
            "indirect claims even without fault or negligence by the indemnifying party."
        ),
        suggested_improvement=(
            "Limit indemnification to third-party claims directly caused by breach, gross negligence, or "
            "willful misconduct, and make the obligation mutual where appropriate."
        ),
    ),
    RiskRule(
        rule_id="AUTO_RENEWAL_NO_OPTOUT",
        title="Automatic Renewal Without Clear Opt-Out Window",
        risk_category="Term & Renewal",
        severity="high",
        score=0.80,
        pattern=re.compile(
            r"\b(automatically\s+renew|auto-renew|renew\s+automatically\s+for\s+successive)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(\d+\s*(?:days?|months?)\s*(?:prior\s+)?(?:written\s+)?notice)\b",
            re.IGNORECASE,
        ),
        explanation=(
            "The contract includes an automatic renewal mechanism without specifying a clear advance "
            "notice window or opt-out deadline, risking unintended lock-in."
        ),
        suggested_improvement=(
            "Specify a clear opt-out period (e.g., written notice at least 30 or 60 days prior to the "
            "end of the then-current term) or require affirmative written consent to renew."
        ),
    ),
    RiskRule(
        rule_id="MISSING_NOTICE_PERIOD",
        title="Termination Without Defined Notice Period",
        risk_category="Termination",
        severity="medium",
        score=0.65,
        pattern=re.compile(
            r"\b(terminat(?:e|ed|ion)\s+(?:at\s+any\s+time|immediately|in\s+writing)\s+(?:for\s+convenience|without\s+cause)?)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(\d+\s*(?:calendar\s+|business\s+)?days?['’]?\s*(?:prior\s+)?(?:written\s+)?notice)\b",
            re.IGNORECASE,
        ),
        explanation=(
            "The termination language lacks a specific advance notice period (in days), which can lead "
            "to abrupt service disruption or disputes over wind-down obligations."
        ),
        suggested_improvement=(
            "Add an explicit written notice period (e.g., 'upon 30 days' prior written notice') and "
            "define transition assistance or fee proration upon termination."
        ),
    ),
    RiskRule(
        rule_id="INDEFINITE_CONFIDENTIALITY",
        title="Perpetual or Indefinite Confidentiality Duration",
        risk_category="Confidentiality",
        severity="medium",
        score=0.60,
        pattern=re.compile(
            r"\b(indefinite\s+period|in\s+perpetuity|perpetual(?:ly)?\s+confidential|"
            r"survive\s+termination\s+(?:indefinitely|without\s+limitation|forever))\b",
            re.IGNORECASE,
        ),
        explanation=(
            "Confidentiality obligations that last indefinitely or without time limitation impose "
            "long-term compliance burdens beyond standard commercial practice."
        ),
        suggested_improvement=(
            "Cap confidentiality survival at a fixed term (typically 3 to 5 years post-termination), "
            "with perpetual protection reserved strictly for statutory trade secrets."
        ),
    ),
    RiskRule(
        rule_id="UNRESTRICTED_DISCRETION",
        title="Unilateral / Unrestricted Discretion",
        risk_category="Governance & Control",
        severity="high",
        score=0.78,
        pattern=re.compile(
            r"\b(sole\s+(?:and\s+absolute\s+)?discretion|absolute\s+discretion|"
            r"unfettered\s+discretion|may\s+modify\s+at\s+any\s+time\s+without\s+notice)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(acting\s+reasonably|reasonable\s+discretion|not\s+to\s+be\s+unreasonably\s+withheld)\b",
            re.IGNORECASE,
        ),
        explanation=(
            "Granting one party 'sole' or 'absolute' discretion without a reasonableness standard allows "
            "unilateral decisions that may adversely affect the counterparty."
        ),
        suggested_improvement=(
            "Qualify discretion with an objective standard such as 'acting reasonably and in good faith' "
            "or 'not to be unreasonably withheld, conditioned, or delayed'."
        ),
    ),
    RiskRule(
        rule_id="VAGUE_TIME_EXPRESSION",
        title="Ambiguous or Vague Timing Obligation",
        risk_category="Ambiguity",
        severity="low",
        score=0.40,
        pattern=re.compile(
            r"\b(promptly|within\s+a\s+reasonable\s+time|as\s+soon\s+as\s+practicable|"
            r"in\s+due\s+course|timely\s+manner)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(within\s+\d+\s*(?:hours?|days?|business\s+days?))\b",
            re.IGNORECASE,
        ),
        explanation=(
            "Vague timing phrases like 'promptly' or 'reasonable time' are subjective and frequently "
            "cause disagreements during incident response, invoicing, or breach cure."
        ),
        suggested_improvement=(
            "Replace subjective timing language with a concrete deadline (e.g., 'within 5 business days' "
            "or 'within 48 hours')."
        ),
    ),
    RiskRule(
        rule_id="AMBIGUOUS_PAYMENT_TERMS",
        title="Ambiguous Payment Deadline or Unclear Invoicing",
        risk_category="Payment & Fees",
        severity="medium",
        score=0.62,
        pattern=re.compile(
            r"\b(fees?\s+shall\s+be\s+paid\s+(?:promptly|upon\s+demand|from\s+time\s+to\s+time)|"
            r"payment\s+due\s+immediately\s+upon\s+receipt)\b",
            re.IGNORECASE,
        ),
        negative_pattern=re.compile(
            r"\b(net\s+\d+|within\s+\d+\s*(?:calendar\s+|business\s+)?days?)\b",
            re.IGNORECASE,
        ),
        explanation=(
            "Payment obligations lack a clear Net-XX day window or dispute mechanism, creating cash-flow "
            "and late-fee ambiguity."
        ),
        suggested_improvement=(
            "Define an explicit payment term (e.g., 'Net 30 days from receipt of an undisputed invoice') "
            "and specify a good-faith invoice dispute procedure."
        ),
    ),
]


class RiskEngine:
    """
    Deterministic rule-based legal risk detector that pairs regex/pattern evidence
    with BERT clause category context.
    """

    def __init__(self, rules: Optional[List[RiskRule]] = None):
        self.rules = rules if rules is not None else RISK_RULES

    def analyze(
        self,
        clause_text: str,
        predicted_category: Optional[str] = None,
        confidence: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        if not clause_text or not clause_text.strip():
            return []

        findings: List[Dict[str, Any]] = []
        for rule in self.rules:
            match = rule.pattern.search(clause_text)
            if not match:
                continue

            if rule.negative_pattern and rule.negative_pattern.search(clause_text):
                continue

            evidence_snippet = match.group(0).strip()
            findings.append({
                "rule_id": rule.rule_id,
                "risk_title": rule.title,
                "risk_category": predicted_category if predicted_category and predicted_category not in ("Other/Uncertain", "Unclassified") else rule.risk_category,
                "severity": rule.severity,
                "score": rule.score,
                "evidence": evidence_snippet,
                "explanation": rule.explanation,
                "suggested_improvement": rule.suggested_improvement,
            })

        return findings
