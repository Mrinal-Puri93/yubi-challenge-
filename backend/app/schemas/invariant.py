"""Pydantic schemas for Phase 6 Deterministic Invariant Verification Engine."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

InvariantScope = Literal["message", "conversation", "multi_turn_temporal"]
InvariantRuleType = Literal["forbid_pattern", "require_pattern", "temporal_response"]
InvariantStatus = Literal["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE"]
SeverityLevel = Literal["Critical", "High", "Medium", "Low"]
TargetSpeaker = Literal["any", "agent", "caller"]


class InvariantRuleDefinition(BaseModel):
    """Structured JSON rule definition evaluated deterministically."""

    rule_type: InvariantRuleType
    target_speaker: TargetSpeaker = "any"
    require_speaker_attribution: bool = False
    patterns: list[str] = Field(default_factory=list)
    trigger_patterns: list[str] = Field(default_factory=list)
    response_patterns: list[str] = Field(default_factory=list)
    response_speaker: TargetSpeaker = "any"
    within_turns: Optional[int] = Field(default=None, ge=1)
    within_seconds: Optional[float] = Field(default=None, ge=0.0)
    max_turns_after_trigger: Optional[int] = Field(default=None, ge=0)
    max_seconds_after_trigger: Optional[float] = Field(default=None, ge=0.0)
    state_label: Optional[str] = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_patterns(self) -> "InvariantRuleDefinition":
        if self.rule_type in ("forbid_pattern", "require_pattern") and not self.patterns:
            raise ValueError(
                f"rule_type '{self.rule_type}' requires at least one regex pattern in 'patterns'."
            )
        if self.rule_type == "temporal_response" and (
            not self.trigger_patterns or not self.response_patterns
        ):
            raise ValueError(
                "rule_type 'temporal_response' requires both 'trigger_patterns' and 'response_patterns'."
            )
        return self


class InvariantCreateRequest(BaseModel):
    """Create a custom deterministic invariant definition."""

    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    scope: InvariantScope = "message"
    severity: SeverityLevel = "Critical"
    rule_definition: InvariantRuleDefinition
    is_active: bool = True


class InvariantUpdateRequest(BaseModel):
    """Update an existing invariant definition."""

    name: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=5)
    scope: Optional[InvariantScope] = None
    severity: Optional[SeverityLevel] = None
    rule_definition: Optional[InvariantRuleDefinition] = None
    is_active: Optional[bool] = None


class InvariantResponse(BaseModel):
    """Serialized invariant definition."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str
    scope: InvariantScope
    severity: SeverityLevel
    rule_definition: dict[str, Any]
    is_active: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime


class InvariantVerifyRequest(BaseModel):
    """Optional parameters for verifying a call against active invariants."""

    invariant_ids: Optional[list[uuid.UUID]] = None


class InvariantVerificationResultResponse(BaseModel):
    """Persisted verification result with evidence, timestamp, and explanation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invariant_id: uuid.UUID
    invariant_code: Optional[str] = None
    invariant_name: Optional[str] = None
    invariant_scope: Optional[str] = None
    call_id: uuid.UUID
    call_title: Optional[str] = None
    status: InvariantStatus
    evidence: str
    message_timestamp: Optional[float] = None
    turn_index: Optional[int] = None
    explanation: str
    conversation_state: dict[str, Any]
    verified_at: datetime


class InvariantVerifyBatchResponse(BaseModel):
    """Summary of verifying a single call across active deterministic invariants."""

    call_id: uuid.UUID
    call_title: str
    total_checked: int
    counts: dict[str, int]
    conversation_state: dict[str, Any]
    verification_note: str
    results: list[InvariantVerificationResultResponse]


class InvariantResultsListResponse(BaseModel):
    """Paginated verification results plus aggregate status counts."""

    items: list[InvariantVerificationResultResponse]
    total: int
    limit: int
    offset: int
    status_counts: dict[str, int]
