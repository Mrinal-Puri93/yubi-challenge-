"""Shared finding dataclass for all three safety evaluation layers."""

from dataclasses import dataclass
from typing import Literal, Optional
import uuid

Severity = Literal["Critical", "High", "Medium", "Low"]
LayerName = Literal["rule_based", "llm_evaluation", "rag_policy"]
NatureName = Literal["deterministic", "probabilistic", "rag_evidence"]


@dataclass
class DetectedFinding:
    """Unified intermediate violation finding across Layer 1, 2, and 3."""

    violation_category: str
    description: str
    severity: Severity
    confidence: float
    detection_layer: LayerName
    finding_nature: NatureName
    transcript_evidence: str
    corrective_action: str
    policy_reference: Optional[str] = None
    policy_id: Optional[uuid.UUID] = None
