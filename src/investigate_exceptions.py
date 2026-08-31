"""
Exception-investigator agent.

Deliberately narrow scope: this only ever sees the exception queue produced
by match_engine.py (10 rows out of 200). It never sees, and cannot silently
override, the 190 clean matches - that boundary is the whole point of the
architecture.

Run:
    export ANTHROPIC_API_KEY=sk-ant-...   (your own shell, not in chat)
    python3 investigate_exceptions.py
"""
import json
import os
import sys
from datetime import datetime, timezone
import anthropic

CONFIDENCE_AUTO_APPROVE = 85  # >= this -> auto-approved, else human review

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")

api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

with open(os.path.join(OUTPUT_DIR, "exceptions.json")) as f:
    exceptions = json.load(f)


def investigate(exception: dict) -> dict:
    prompt = f"""You are a reconciliation exception investigator for a finance
team. You will be shown one unmatched or mismatched transaction between a
GL ledger and a bank statement. Propose a resolution and a confidence score.

Exception reason flagged by the matching engine: {exception['reason']}
GL row: {exception['gl_row']}
Bank candidate(s): {exception['bank_candidates']}

Respond with ONLY valid JSON, no other text:
{{"resolution": "<one sentence, plain language>", "confidence": <integer 0-100>, "rationale": "<one sentence, why this confidence level>"}}"""

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.content[0].text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {"resolution": "PARSE_ERROR", "confidence": 0, "rationale": raw}
    return parsed


# Exception categories where the *policy question itself* (e.g. "is a 2-day
# settlement lag acceptable?") belongs to a human, not a confidence score.
# Discovered empirically: the agent was silently overriding DATE_TOLERANCE_DAYS=0
# on every date_mismatch case, always at exactly 85% confidence - i.e. inventing
# a tolerance policy nobody authorized. This is the fix.
NEVER_AUTO_APPROVE_REASONS = {"date_mismatch", "amount_and_date_mismatch"}


def route(resolution: dict, reason: str) -> str:
    if reason in NEVER_AUTO_APPROVE_REASONS:
        return "needs_human_review"
    return "auto_approved" if resolution["confidence"] >= CONFIDENCE_AUTO_APPROVE else "needs_human_review"


def main():
    results = []
    audit_log = []

    try:
        for exc in exceptions:
            resolution = investigate(exc)
            decision = route(resolution, exc["reason"])

            result = {
                "txn_id": exc["txn_id"],
                "reason": exc["reason"],
                "resolution": resolution["resolution"],
                "confidence": resolution["confidence"],
                "rationale": resolution.get("rationale", ""),
                "decision": decision,
            }
            results.append(result)

            audit_log.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "txn_id": exc["txn_id"],
                "matcher_reason": exc["reason"],
                "agent_resolution": resolution["resolution"],
                "agent_confidence": resolution["confidence"],
                "decision": decision,
                "auto_approve_threshold": CONFIDENCE_AUTO_APPROVE,
            })

            print(f"txn_id={exc['txn_id']:>12}  confidence={resolution['confidence']:>3}  -> {decision}")
            print(f"    resolution: {resolution['resolution']}")
    except anthropic.AuthenticationError as err:
        print(f"\n[Anthropic Authentication Error] {err.message}")
        print("Your ANTHROPIC_API_KEY appears to be invalid or unauthorized.")
        print("Please verify your API key and export it in your shell:")
        print("  export ANTHROPIC_API_KEY=\"sk-ant-...\"")
        sys.exit(1)
    except anthropic.APIError as err:
        print(f"\n[Anthropic API Error] {err.message}")
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    results_path = os.path.join(OUTPUT_DIR, "investigation_results.json")
    audit_log_path = os.path.join(OUTPUT_DIR, "audit_log.jsonl")

    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    with open(audit_log_path, "w") as f:
        for entry in audit_log:
            f.write(json.dumps(entry) + "\n")

    auto = sum(1 for r in results if r["decision"] == "auto_approved")
    review = len(results) - auto
    print(f"\n{auto} auto-approved, {review} escalated to human review")
    print(f"Saved: {results_path}, {audit_log_path}")


if __name__ == "__main__":
    main()