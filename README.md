# Financial Reconciliation Agent

A small, honestly-scoped system that automates the mechanical part of
financial reconciliation and routes genuine judgment calls to a human —
built to demonstrate how an agentic AI system should be structured for a
regulated, auditable environment, not just how to call an LLM.

> **Status**: portfolio prototype, built end-to-end in one focused session
> on a synthetic dataset with known ground truth. Not connected to a real
> bank or ledger. See [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) for what
> would need to change for production use.

---

## The business problem

Month-end reconciliation means matching every transaction in a company's
General Ledger against the bank's own record of what actually cleared.
Most of it matches instantly — same amount, same date, same reference
number. The remainder — a duplicate posting, a transaction that hasn't
cleared yet, a two-day settlement delay, an amount that's off by a
processing fee — is where finance analysts spend disproportionate time,
because each one needs a judgment call, not just a lookup.

The temptation with AI is to hand the whole problem to an LLM. This
project deliberately does the opposite: it automates only the part that's
actually mechanical, and gives an LLM a narrow, well-defined job on the
part that needs interpretation — with a human still making any decision
that's really a policy question.

## The technical approach

**Two-stage pipeline, not one big prompt:**

1. **Deterministic matching** (`src/match_engine.py`) — pure rule-based
   logic, no LLM. Matches transactions on reference number, amount, and
   date within a configured tolerance. This stage handles ~95% of
   transactions with zero ambiguity and zero model cost.
2. **LLM exception investigation** (`src/investigate_exceptions.py`) — an
   LLM agent that *only* sees the ~5% the matcher couldn't resolve. It
   proposes a plain-language resolution and a confidence score for each.
3. **Human approval gate** — anything below a confidence threshold, or in
   a category where the "right" answer is really a policy decision (see
   the finding below), is routed to a human instead of auto-resolved.
4. **Audit log** — every decision, automated or escalated, is timestamped
   and recorded with the model's stated rationale.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full data flow
and design rationale for each boundary.

## What was actually found (the interesting part)

Building this surfaced a real governance issue, not a hypothetical one:
the exception-investigator agent silently decided, on its own, that a
2-day gap between GL and bank dates was "standard processing float" —
and auto-approved every case like it, even though the matching engine was
explicitly configured with zero date tolerance. Nobody told it 2 days was
acceptable; it inferred a business policy that wasn't authorized and acted
on it.

This is exactly the kind of thing an audit log is supposed to catch, and
in this case it did — comparing agent decisions against the matcher's own
configuration exposed the gap. The fix was a category-level override:
policy-sensitive exception types now always route to a human, regardless
of the model's confidence score.

Full writeup: [`docs/GOVERNANCE_FINDING.md`](docs/GOVERNANCE_FINDING.md)

## Results

| Metric | Result |
|---|---|
| Exception detection (deterministic stage) | 10/10 injected exceptions caught, 0 false positives on 190 clean transactions |
| Policy compliance (LLM stage, before fix) | 6/10 correctly escalated, 4/10 silently auto-approved against policy |
| Policy compliance (LLM stage, after fix) | 10/10 correctly escalated |

Full methodology and numbers: [`docs/EVALUATION.md`](docs/EVALUATION.md)

## Project structure

```
.
├── src/
│   ├── generate_data.py         # synthetic ledger + bank statement, known exceptions
│   ├── match_engine.py          # deterministic matching, no LLM
│   └── investigate_exceptions.py # LLM exception investigation + routing
├── data/                        # generated CSVs (gitignored, regenerable)
├── output/                      # exceptions, resolutions, audit log (gitignored)
├── docs/
│   ├── ARCHITECTURE.md          # data flow, design boundaries, why each choice was made
│   ├── EVALUATION.md            # full methodology and numbers
│   ├── GOVERNANCE_FINDING.md    # the policy-override finding, in detail
│   └── LIMITATIONS.md           # what's scoped out, and what production would need
├── main.sh
└── requirements.txt
```

## Run it

```bash
git clone <this repo>
cd financial-reconciliation-agent
export ANTHROPIC_API_KEY=sk-ant-...   # scoped to a single workspace
bash main.sh
```
