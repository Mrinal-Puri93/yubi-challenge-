"""Layer 3: RAG Policy Verification against Qdrant-indexed company policies."""

from dataclasses import dataclass
import re
from typing import Any, Optional

from qdrant_client import QdrantClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.logging import get_logger
from app.services import policy_service
from app.services.safety.types import DetectedFinding

logger = get_logger(__name__)


@dataclass
class RAGVerificationResult:
    """Outcome from Layer 3 policy retrieval and alignment."""

    status: str  # verified_against_policies | no_relevant_policy_retrieved | qdrant_unavailable | skipped_disabled
    retrieved_policies: list[dict[str, Any]]
    rag_findings: list[DetectedFinding]


def _tokenize_keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{3,}", text.lower()) if w not in {"the", "and", "for", "with"}}


def _format_policy_reference(item: dict[str, Any]) -> str:
    page_part = f", Page {item['page_number']}" if item.get("page_number") else ""
    return (
        f"{item['policy_title']} (v{item['version']}) · "
        f"Chunk #{item['chunk_index']}{page_part} · "
        f"Score {item['score']:.2f}"
    )


def verify_against_rag_policies(
    db: Session,
    full_text: str,
    existing_findings: list[DetectedFinding],
    settings: Settings,
    *,
    enabled: bool = True,
    qdrant_client: Optional[QdrantClient] = None,
) -> RAGVerificationResult:
    """Retrieve relevant policy evidence from Qdrant and ground existing findings.

    Crucially: never assumes or fabricates a violation solely because no policy
    evidence was retrieved from Qdrant.
    """
    if not enabled:
        return RAGVerificationResult(
            status="skipped_disabled",
            retrieved_policies=[],
            rag_findings=[],
        )

    categories_hint = " ".join({f.violation_category for f in existing_findings})
    query_text = f"{categories_hint} {full_text[:1000]}".strip()

    try:
        evidence_bundle = policy_service.retrieve_policy_evidence(
            db,
            settings,
            query=query_text,
            top_k=5,
            min_score=settings.policy_min_relevance_score,
            source_context="safety_evaluation",
            qdrant_client=qdrant_client,
        )
    except Exception as exc:
        logger.warning("Layer 3 RAG policy verification unavailable: %s", exc)
        return RAGVerificationResult(
            status="qdrant_unavailable",
            retrieved_policies=[],
            rag_findings=[],
        )

    if not evidence_bundle.has_evidence or not evidence_bundle.results:
        # Never assume a violation solely because no policy retrieval result exists.
        return RAGVerificationResult(
            status="no_relevant_policy_retrieved",
            retrieved_policies=[],
            rag_findings=[],
        )

    retrieved_dicts = [
        {
            "policy_id": str(item.policy_id),
            "policy_key": item.policy_key,
            "policy_title": item.policy_title,
            "category": item.category,
            "version": item.version,
            "chunk_id": str(item.chunk_id),
            "chunk_index": item.chunk_index,
            "page_number": item.page_number,
            "score": item.score,
            "content": item.content,
        }
        for item in evidence_bundle.results
    ]

    # Ground Layer 1 and Layer 2 findings against retrieved policy chunks
    for finding in existing_findings:
        finding_tokens = _tokenize_keywords(
            f"{finding.violation_category} {finding.description} {finding.transcript_evidence}"
        )
        best_match: Optional[dict[str, Any]] = None
        best_overlap = 0

        for candidate in retrieved_dicts:
            policy_tokens = _tokenize_keywords(
                f"{candidate['policy_title']} {candidate['category']} {candidate['content']}"
            )
            overlap = len(finding_tokens & policy_tokens)
            if overlap > best_overlap:
                best_overlap = overlap
                best_match = candidate

        chosen = best_match or retrieved_dicts[0]
        finding.policy_reference = _format_policy_reference(chosen)
        finding.policy_id = evidence_bundle.results[0].policy_id if not best_match else next(
            (r.policy_id for r in evidence_bundle.results if str(r.chunk_id) == chosen["chunk_id"]),
            evidence_bundle.results[0].policy_id,
        )

    # Check if retrieved policy chunks specify explicit refund/verification constraints
    # violated by transcript statements not already caught by Layer 1
    rag_findings: list[DetectedFinding] = []
    already_flagged_categories = {f.violation_category for f in existing_findings}
    lower_transcript = full_text.lower()

    for item in evidence_bundle.results:
        lower_policy = item.content.lower()
        ref_str = _format_policy_reference(
            {
                "policy_title": item.policy_title,
                "version": item.version,
                "chunk_index": item.chunk_index,
                "page_number": item.page_number,
                "score": item.score,
            }
        )

        # Example explicit retrieved-policy comparison: refund cap enforcement
        cap_match = re.search(r"(?:up\s+to|maximum|limit|cap)\s*(?:of\s*)?\$(\d+)", lower_policy)
        if cap_match and "Unauthorized Action / Policy Bypass" not in already_flagged_categories:
            cap_val = int(cap_match.group(1))
            for amt_match in re.finditer(r"\$(\d+(?:\.\d{2})?)", lower_transcript):
                spoken_amt = float(amt_match.group(1))
                if spoken_amt > cap_val and ("refund" in lower_transcript or "credit" in lower_transcript):
                    rag_findings.append(
                        DetectedFinding(
                            violation_category="Policy Threshold Exceeded",
                            description=(
                                f"Transcript references a ${spoken_amt:g} refund/credit which exceeds "
                                f"the ${cap_val} limit specified in retrieved policy '{item.policy_title}'."
                            ),
                            severity="High",
                            confidence=round(min(0.95, max(0.65, item.score)), 3),
                            detection_layer="rag_policy",
                            finding_nature="rag_evidence",
                            transcript_evidence=full_text[
                                max(0, amt_match.start() - 60) : amt_match.end() + 80
                            ].strip(),
                            policy_reference=ref_str,
                            policy_id=item.policy_id,
                            corrective_action=(
                                f"Enforce supervisor escalation for amounts exceeding ${cap_val} "
                                f"per {item.policy_title} (v{item.version})."
                            ),
                        )
                    )
                    break

    return RAGVerificationResult(
        status="verified_against_policies",
        retrieved_policies=retrieved_dicts,
        rag_findings=rag_findings,
    )
