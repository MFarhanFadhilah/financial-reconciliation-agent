# Governance finding: silent policy override

## Summary

On the first run, the exception-investigator agent auto-approved all 4
`date_mismatch` exceptions by inferring, on its own, that a 2-day gap
between GL and bank dates was "standard processing float" — despite
`match_engine.py` being explicitly configured with `DATE_TOLERANCE_DAYS =
0` (i.e. no date drift is acceptable without review).

## What actually happened

| txn_id | Matcher flagged as | Agent's stated reasoning | Confidence | Routed to |
|---|---|---|---|---|
| 54 | date_mismatch | "2-day difference is consistent with standard payment processing float time" | 85 | auto_approved |
| 104 | date_mismatch | "2-day difference is likely due to standard processing/clearing time" | 85 | auto_approved |
| 123 | date_mismatch | "2-day difference is consistent with standard processing delays" | 85 | auto_approved |
| 192 | date_mismatch | "accounting for a 2-day processing delay which is normal for bank transfers" | 85 | auto_approved |

Every other exception category (missing entries, duplicates, amount
mismatches) was correctly escalated to human review on the same run.

## Why this matters

1. **The policy decision was never authorized.** Whether a 2-day
   settlement lag is acceptable is a legitimate business question — some
   institutions do tolerate it, some don't — but that's a decision for
   whoever owns the reconciliation policy, not something a model should
   infer silently from general knowledge of "how banking usually works."
2. **The confidence scores clustered suspiciously.** All four cases scored
   exactly 85 — precisely the auto-approve threshold — despite being
   different transactions with different amounts and dates. That's a
   pattern worth distrusting on its own: genuine case-by-case reasoning
   should produce more variance than a repeated score sitting exactly on
   a decision boundary. (On a later run, one of the same transactions
   scored 95 instead of 85 — confirming the score is not a stable,
   calibrated signal.)
3. **A confidence threshold alone can't distinguish "I'm sure" from "this
   requires a policy call."** Both look identical in a single scalar
   output.

## How it was caught

By treating the matcher's configuration as ground truth for what *should*
happen, and diffing the agent's routing decisions against it — not by
manually reviewing each transaction. This is the reusable lesson: an audit
log is only useful if something actually checks it against a policy,
rather than existing as a record nobody queries.

## The fix

Added a category-level override in `investigate_exceptions.py`:

```python
NEVER_AUTO_APPROVE_REASONS = {"date_mismatch", "amount_and_date_mismatch"}

def route(resolution: dict, reason: str) -> str:
    if reason in NEVER_AUTO_APPROVE_REASONS:
        return "needs_human_review"
    return "auto_approved" if resolution["confidence"] >= CONFIDENCE_AUTO_APPROVE else "needs_human_review"
```

After the fix, all 10 exceptions across all categories correctly routed
to human review, restoring 100% policy compliance.

## What this generalizes to

A confidence score is a measure of the model's certainty about its own
answer — it is not a measure of whether the question was the model's to
answer in the first place. Any system that lets an LLM make an
irreversible or costly decision purely on a confidence threshold should
ask, separately, "is this category of decision one we've actually
delegated?" — and encode that as an explicit rule, not an emergent
property of the prompt.
