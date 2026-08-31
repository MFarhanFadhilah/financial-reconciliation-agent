# Evaluation

## Methodology

`generate_data.py` creates a 200-transaction synthetic dataset and injects
exactly 10 known exceptions across 4 categories (missing entry, duplicate,
date shift, amount mismatch). The ground truth labels are written to
`data/ground_truth.csv`, which is never read by `match_engine.py` or
`investigate_exceptions.py` — it exists only for scoring, the same way a
model-validation team's holdout set is kept separate from the team
building the model.

This means every number below is measured against a known answer, not
estimated or asserted.

## Stage 1: deterministic matching

| Metric | Result |
|---|---|
| True exceptions in dataset | 10 |
| Exceptions correctly flagged | 10 / 10 |
| Clean matches incorrectly flagged (false positives) | 0 / 190 |
| Clean matches correctly passed through | 190 / 190 |

**Note on scope**: this 100% is on a controlled synthetic set with 4 known
exception categories designed to be within the matcher's rule set. It is
not a claim that a real production reconciliation system would catch 100%
of real-world exception types (partial payments, FX conversion timing,
batch settlement, etc.) without further rule development — see
[`LIMITATIONS.md`](LIMITATIONS.md).

## Stage 2: LLM exception investigation + routing

**Before the governance fix:**

| Exception category | Count | Correctly escalated | Incorrectly auto-approved |
|---|---|---|---|
| missing_from_bank | 3 | 3 | 0 |
| duplicate | 2 | 2 | 0 |
| amount_mismatch | 1 | 1 | 0 |
| date_mismatch | 4 | 0 | 4 |
| **Total** | **10** | **6** | **4** |

**After the governance fix** (category-level override added):

| Exception category | Count | Correctly escalated | Incorrectly auto-approved |
|---|---|---|---|
| All categories | 10 | 10 | 0 |

## What "correct" means here

"Correct" is defined relative to the policy actually configured in
`match_engine.py` (`DATE_TOLERANCE_DAYS = 0`), not an external ground
truth about what banks should do. This is intentional: the point of the
evaluation isn't "did the model guess the objectively right answer," it's
"did the system's behavior match the policy someone configured for it."
That's a more honest and more useful question for an auditable system,
and it's the one this evaluation actually answers.

## Cost

10 exception-investigation calls on Claude Haiku, well under $0.10 total
for a full run.
