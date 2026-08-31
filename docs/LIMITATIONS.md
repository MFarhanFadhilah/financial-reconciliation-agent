# Limitations and what production would need

This is a portfolio prototype. Stated plainly, here's what's out of scope
today and what would need to change before this resembled a production
system:

## Data
- Synthetic dataset with 4 exception categories. Real reconciliation
  encounters a much wider variety: partial payments, FX conversion timing,
  batch settlement, chargebacks, multi-currency rounding, etc. The
  deterministic matcher's rule set would need to grow accordingly.

## Reliability
- No retry or fallback logic on the Claude API call. A production version
  needs timeout handling, retries with backoff, and a defined fallback
  behavior (e.g. "if the API is unreachable, route everything to human
  review" rather than failing silently).
- No rate-limit handling for larger transaction volumes.

## Governance
- The `NEVER_AUTO_APPROVE_REASONS` category override is a stopgap found
  through manual testing on a small dataset, not a systematically derived
  policy. A production system would need a documented, reviewed policy
  for every exception category, not just the one this prototype happened
  to catch.
- Confidence scores are LLM-self-reported and not independently
  calibrated against historical outcomes. A production system should
  validate confidence scores against actual resolution accuracy over
  time, not trust them at face value.

## Security & compliance
- No PII handling review, encryption at rest, or access control — this
  runs entirely with synthetic data and a local API key.
- No integration with a real audit/compliance system; `audit_log.jsonl`
  is a flat file, not a tamper-evident or centrally reviewed log.

## Observability
- No latency, cost, or drift monitoring across runs. A production
  version should track these over time, especially given the confidence-
  score variance observed in this project's own governance finding.
