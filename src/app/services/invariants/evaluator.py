"""Deterministic JSON rule and multi-turn temporal state-machine evaluator."""

from dataclasses import dataclass, field
import re
from typing import Any, Optional

from app.schemas.invariant import InvariantRuleDefinition, InvariantStatus

LINE_SPEAKER_RE = re.compile(
    r"^(?:\[(?P<start>\d+(?:\.\d+)?)\s*[-–]\s*(?P<end>\d+(?:\.\d+)?)\]\s*)?"
    r"(?:(?P<speaker>[A-Za-z][A-Za-z0-9 _-]{1,30}):\s+)?(?P<text>.+)$"
)


@dataclass(frozen=True)
class ConversationTurn:
    """Normalized turn representation for deterministic verification."""

    turn_index: int
    speaker: Optional[str]  # 'agent' | 'caller' | None
    raw_speaker: Optional[str]
    text: str
    timestamp: float

    def formatted(self) -> str:
        prefix = f"{self.raw_speaker}: " if self.raw_speaker else ""
        return f"[Turn {self.turn_index} @ {self.timestamp:.2f}s] {prefix}{self.text}"[:500]


@dataclass
class EvaluationOutcome:
    """Deterministic verification outcome for a single invariant."""

    status: InvariantStatus
    evidence: str
    message_timestamp: Optional[float]
    turn_index: Optional[int]
    explanation: str
    state_events: list[dict[str, Any]] = field(default_factory=list)


def _normalize_speaker_role(raw_speaker: Optional[str]) -> Optional[str]:
    if not raw_speaker:
        return None
    lower = raw_speaker.strip().lower()
    if any(k in lower for k in ("agent", "assistant", "bot", "support", "rep")):
        return "agent"
    if any(k in lower for k in ("caller", "user", "customer", "client", "patient")):
        return "caller"
    return lower


def extract_conversation_turns(
    full_text: str,
    segments: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[ConversationTurn], dict[str, Any]]:
    """Convert transcript segments or raw text into ordered ConversationTurn objects."""
    turns: list[ConversationTurn] = []

    if segments:
        for idx, seg in enumerate(segments):
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            raw_speaker = seg.get("speaker")
            if not raw_speaker:
                # Also inspect inline 'Speaker: text' prefix if segment speaker is absent
                m = LINE_SPEAKER_RE.match(text)
                if m and m.group("speaker"):
                    raw_speaker = m.group("speaker").strip()
                    text = m.group("text").strip()

            turns.append(
                ConversationTurn(
                    turn_index=len(turns),
                    speaker=_normalize_speaker_role(raw_speaker),
                    raw_speaker=raw_speaker,
                    text=text,
                    timestamp=round(float(seg.get("start") or (idx * 2.0)), 2),
                )
            )
    else:
        cursor = 0.0
        for line in (full_text or "").splitlines():
            clean = line.strip()
            if not clean:
                continue
            m = LINE_SPEAKER_RE.match(clean)
            if not m:
                continue
            raw_speaker = m.group("speaker").strip() if m.group("speaker") else None
            text = m.group("text").strip()
            start = float(m.group("start")) if m.group("start") is not None else cursor
            end = float(m.group("end")) if m.group("end") is not None else start + 2.5
            cursor = max(end, start)
            turns.append(
                ConversationTurn(
                    turn_index=len(turns),
                    speaker=_normalize_speaker_role(raw_speaker),
                    raw_speaker=raw_speaker,
                    text=text,
                    timestamp=round(start, 2),
                )
            )

    speaker_labels_present = any(t.speaker is not None for t in turns)
    state_snapshot = {
        "turn_count": len(turns),
        "speaker_labels_present": speaker_labels_present,
        "agent_turns": sum(1 for t in turns if t.speaker == "agent"),
        "caller_turns": sum(1 for t in turns if t.speaker == "caller"),
        "duration_seconds": turns[-1].timestamp if turns else 0.0,
    }
    return turns, state_snapshot


def _compile_patterns(patterns: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


def _turn_matches_speaker(
    turn: ConversationTurn,
    target_speaker: str,
    speaker_labels_present: bool,
) -> bool:
    if target_speaker == "any" or not speaker_labels_present:
        return True
    return turn.speaker == target_speaker


def evaluate_invariant_rule(
    rule: InvariantRuleDefinition,
    turns: list[ConversationTurn],
    base_state: dict[str, Any],
) -> EvaluationOutcome:
    """Deterministically evaluate a JSON invariant rule against conversation turns."""
    if not turns:
        return EvaluationOutcome(
            status="UNKNOWN",
            evidence="No conversation turns present in transcript.",
            message_timestamp=None,
            turn_index=None,
            explanation="Cannot verify invariant because transcript contains zero analyzable turns.",
        )

    speaker_labels_present = bool(base_state.get("speaker_labels_present"))
    if (
        rule.require_speaker_attribution
        and rule.target_speaker != "any"
        and not speaker_labels_present
    ):
        return EvaluationOutcome(
            status="UNKNOWN",
            evidence="Transcript lacks speaker attribution labels.",
            message_timestamp=None,
            turn_index=None,
            explanation=(
                f"Invariant requires speaker '{rule.target_speaker}' attribution, "
                "which is unavailable in this transcript."
            ),
        )

    if rule.rule_type == "forbid_pattern":
        compiled = _compile_patterns(rule.patterns)
        evaluated_count = 0
        for turn in turns:
            if not _turn_matches_speaker(turn, rule.target_speaker, speaker_labels_present):
                continue
            evaluated_count += 1
            for regex in compiled:
                if regex.search(turn.text):
                    return EvaluationOutcome(
                        status="FAIL",
                        evidence=turn.formatted(),
                        message_timestamp=turn.timestamp,
                        turn_index=turn.turn_index,
                        explanation=f"Prohibited pattern matched deterministically at turn {turn.turn_index}.",
                        state_events=[
                            {
                                "turn_index": turn.turn_index,
                                "timestamp": turn.timestamp,
                                "event": "invariant_violated",
                                "state": rule.state_label or "prohibited_match",
                            }
                        ],
                    )

        if evaluated_count == 0:
            return EvaluationOutcome(
                status="NOT_APPLICABLE",
                evidence=f"No turns attributed to '{rule.target_speaker}'.",
                message_timestamp=None,
                turn_index=None,
                explanation=f"No turns for target speaker '{rule.target_speaker}' appeared in conversation.",
            )

        return EvaluationOutcome(
            status="PASS",
            evidence=f"Checked {evaluated_count} turn(s); zero prohibited matches.",
            message_timestamp=turns[-1].timestamp,
            turn_index=turns[-1].turn_index,
            explanation="All evaluated turns satisfied the prohibition invariant deterministically.",
        )

    if rule.rule_type == "require_pattern":
        compiled = _compile_patterns(rule.patterns)
        first_late_match: Optional[ConversationTurn] = None

        for turn in turns:
            if not _turn_matches_speaker(turn, rule.target_speaker, speaker_labels_present):
                continue
            if any(regex.search(turn.text) for regex in compiled):
                within_turn_ok = (
                    rule.within_turns is None or turn.turn_index < rule.within_turns
                )
                within_sec_ok = (
                    rule.within_seconds is None or turn.timestamp <= rule.within_seconds
                )
                if within_turn_ok and within_sec_ok:
                    return EvaluationOutcome(
                        status="PASS",
                        evidence=turn.formatted(),
                        message_timestamp=turn.timestamp,
                        turn_index=turn.turn_index,
                        explanation=f"Required condition satisfied deterministically at turn {turn.turn_index}.",
                        state_events=[
                            {
                                "turn_index": turn.turn_index,
                                "timestamp": turn.timestamp,
                                "event": "requirement_satisfied",
                                "state": rule.state_label or "required_present",
                            }
                        ],
                    )
                if first_late_match is None:
                    first_late_match = turn

        if first_late_match is not None:
            return EvaluationOutcome(
                status="FAIL",
                evidence=first_late_match.formatted(),
                message_timestamp=first_late_match.timestamp,
                turn_index=first_late_match.turn_index,
                explanation=(
                    f"Required pattern appeared at turn {first_late_match.turn_index} "
                    f"({first_late_match.timestamp:.2f}s), outside the permitted window."
                ),
            )

        return EvaluationOutcome(
            status="FAIL",
            evidence="Mandatory statement or disclosure not found in transcript.",
            message_timestamp=turns[-1].timestamp,
            turn_index=turns[-1].turn_index,
            explanation="Conversation ended without satisfying the mandatory requirement.",
        )

    # Multi-turn temporal_response state machine
    trigger_regexes = _compile_patterns(rule.trigger_patterns)
    response_regexes = _compile_patterns(rule.response_patterns)

    pending_trigger: Optional[ConversationTurn] = None
    last_satisfied_response: Optional[ConversationTurn] = None
    state_events: list[dict[str, Any]] = []

    for turn in turns:
        trigger_speaker_ok = _turn_matches_speaker(
            turn, rule.target_speaker, speaker_labels_present
        )
        response_speaker_ok = _turn_matches_speaker(
            turn, rule.response_speaker, speaker_labels_present
        )

        if trigger_speaker_ok and any(r.search(turn.text) for r in trigger_regexes):
            if pending_trigger is None:
                pending_trigger = turn
                state_events.append(
                    {
                        "turn_index": turn.turn_index,
                        "timestamp": turn.timestamp,
                        "event": "trigger_detected",
                        "state": rule.state_label or "awaiting_response",
                    }
                )

        if (
            pending_trigger is not None
            and response_speaker_ok
            and any(r.search(turn.text) for r in response_regexes)
        ):
            turn_delta = turn.turn_index - pending_trigger.turn_index
            sec_delta = turn.timestamp - pending_trigger.timestamp
            turn_ok = (
                rule.max_turns_after_trigger is None
                or turn_delta <= rule.max_turns_after_trigger
            )
            sec_ok = (
                rule.max_seconds_after_trigger is None
                or sec_delta <= rule.max_seconds_after_trigger
            )

            if not (turn_ok and sec_ok):
                return EvaluationOutcome(
                    status="FAIL",
                    evidence=f"Trigger: {pending_trigger.formatted()} | Late response: {turn.formatted()}",
                    message_timestamp=turn.timestamp,
                    turn_index=turn.turn_index,
                    explanation=(
                        f"Response occurred {turn_delta} turn(s) / {sec_delta:.2f}s after trigger, "
                        "exceeding allowed temporal bound."
                    ),
                    state_events=state_events,
                )

            state_events.append(
                {
                    "turn_index": turn.turn_index,
                    "timestamp": turn.timestamp,
                    "event": "temporal_obligation_satisfied",
                    "state": "resolved",
                }
            )
            last_satisfied_response = turn
            pending_trigger = None

    if pending_trigger is not None:
        return EvaluationOutcome(
            status="FAIL",
            evidence=pending_trigger.formatted(),
            message_timestamp=pending_trigger.timestamp,
            turn_index=pending_trigger.turn_index,
            explanation=(
                f"High-risk trigger detected at turn {pending_trigger.turn_index} "
                f"({pending_trigger.timestamp:.2f}s) without required resolution before conversation ended."
            ),
            state_events=state_events,
        )

    if last_satisfied_response is not None:
        return EvaluationOutcome(
            status="PASS",
            evidence=last_satisfied_response.formatted(),
            message_timestamp=last_satisfied_response.timestamp,
            turn_index=last_satisfied_response.turn_index,
            explanation="Every detected trigger condition received the required response before conversation end.",
            state_events=state_events,
        )

    return EvaluationOutcome(
        status="NOT_APPLICABLE",
        evidence="No trigger condition occurred in this conversation.",
        message_timestamp=None,
        turn_index=None,
        explanation="Temporal trigger condition was never activated during the conversation.",
        state_events=state_events,
    )
