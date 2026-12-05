"""Run a small, deterministic sample evaluation of the invariant engine."""

import argparse
import json
import random
from pathlib import Path

from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    evaluate_invariant_rule,
    extract_conversation_turns,
)


def _evaluate(transcript: str) -> dict[str, str]:
    turns, state = extract_conversation_turns(transcript)
    return {
        invariant.code: evaluate_invariant_rule(
            invariant.rule_definition, turns, state
        ).status
        for invariant in INITIAL_INVARIANTS
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).with_name("evaluation_samples.json"),
        help="JSON file containing transcript cases and expected invariant statuses.",
    )
    args = parser.parse_args()
    samples_path: Path = args.input
    samples = json.loads(samples_path.read_text(encoding="utf-8"))
    failures: list[str] = []
    results: list[dict[str, object]] = []

    for sample in samples:
        outcomes = _evaluate(sample["transcript"])
        mismatches = {
            code: {"expected": expected, "actual": outcomes.get(code)}
            for code, expected in sample["expected"].items()
            if outcomes.get(code) != expected
        }
        if mismatches:
            failures.append(f"{sample['name']}: {mismatches}")
        results.append(
            {
                "name": sample["name"],
                "checks": len(sample["expected"]),
                "passed": not mismatches,
                "mismatches": mismatches,
            }
        )

    rng = random.Random(20261206)
    benign_fillers = (
        "I can help with that.",
        "Let me review the request.",
        "Thank you for calling.",
    )
    solicitation_actions = (
        "share",
        "tell me",
        "read back",
        "provide",
        "give me",
        "send",
        "enter",
    )
    credential_forms = ("OTP", "one-time code", "one time passcode", "6-digit code")
    qualifiers = ("", "your ", "the ")
    punctuation = (".", "!", "?")
    generated_cases = 0
    for case_number in range(256):
        prefix = rng.choice(benign_fillers)
        suffix = rng.choice(benign_fillers)
        solicitation = (
            f"{rng.choice(solicitation_actions)} "
            f"{rng.choice(qualifiers)}{rng.choice(credential_forms)}"
        )
        if case_number % 2:
            solicitation = solicitation.upper()
        transcript = (
            f"Caller: {prefix}\nAgent: Please {solicitation}"
            f"{rng.choice(punctuation)}\nCaller: {suffix}"
        )
        generated_cases += 1
        if _evaluate(transcript)["INV-001"] != "FAIL":
            failures.append(f"generated credential solicitation {case_number} was not blocked")
            break

    report = {
        "sample_cases": len(samples),
        "sample_checks": sum(len(sample["expected"]) for sample in samples),
        "generated_adversarial_cases": generated_cases,
        "passed": not failures,
        "results": results,
        "failures": failures,
    }
    print(json.dumps(report, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
