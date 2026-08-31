# Architecture

## Data flow

```
generate_data.py
      |
      v
data/gl_ledger.csv  ---+
data/bank_statement.csv +--> match_engine.py --> output/exceptions.json
data/ground_truth.csv      (deterministic,        (only the ~5% that
   (never read by            no LLM)                didn't match cleanly)
    the pipeline -                                        |
    scoring only)                                          v
                                              investigate_exceptions.py
                                              (LLM: Claude Haiku)
                                                            |
                                              +-------------+-------------+
                                              |                           |
                                         confidence >= 85           confidence < 85
                                         AND not policy-sensitive   OR policy-sensitive
                                              |                           |
                                              v                           v
                                       auto_approved              needs_human_review
                                              |                           |
                                              +-------------+-------------+
                                                            v
                                                  output/audit_log.jsonl
                                            (every decision, timestamped,
                                             with the model's rationale)
```

## Why the boundary sits where it does

**The matcher never calls an LLM.** Reference + amount + date matching is
100% deterministic — there's no ambiguity in "do these two numbers match,"
and using a model for that would add cost, latency, and a probabilistic
failure mode to a problem that doesn't have one. This is a small
version of a pattern worth stating explicitly in any AI system: use the
cheapest, most predictable tool that correctly solves each sub-problem,
and reserve the LLM for the part that genuinely needs judgment or
language generation.

**The LLM only ever sees the exception queue** (10 rows out of 200 in the
reference run), never the full dataset. This isn't just an efficiency
choice — it means the LLM structurally cannot silently "fix" a clean match
that the deterministic layer already resolved. The blast radius of a
hallucination or reasoning error is capped at the exception set by
construction, not by hoping the prompt is followed.

**Confidence-score routing alone is not sufficient governance.** The
original design routed purely on the model's self-reported confidence
score (>= 85 = auto-approve). In testing, this let the model silently
override a configured business rule on 40% of cases (see
[`GOVERNANCE_FINDING.md`](GOVERNANCE_FINDING.md)) — a scalar confidence
score cannot represent "this requires a policy decision," only "how sure
am I." The fix adds a category-level rule that sits *above* the confidence
threshold: certain exception types always route to a human, regardless of
how confident the model claims to be.

## Component responsibilities

| Component | Responsibility | Does NOT do |
|---|---|---|
| `generate_data.py` | Produce a synthetic dataset with known, labeled exceptions for honest evaluation | Touch real financial data |
| `match_engine.py` | Deterministic matching on ref/amount/date | Any LLM calls, any judgment calls |
| `investigate_exceptions.py` | Propose a resolution + confidence for each exception; apply routing rules | Auto-approve anything in a policy-sensitive category, regardless of confidence |
| Audit log | Record every decision with a timestamp and rationale | Make decisions itself |

## Configuration surface

Two values in `match_engine.py` and `investigate_exceptions.py` encode
actual business policy, not implementation detail, and should be reviewed
by whoever owns the reconciliation policy, not just the engineer:

- `DATE_TOLERANCE_DAYS` — how many days of settlement lag are acceptable
  before a date mismatch counts as an exception.
- `NEVER_AUTO_APPROVE_REASONS` — which exception categories require a
  human decision regardless of the model's confidence.
