import os
import json
import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")

gl = pd.read_csv(os.path.join(DATA_DIR, "gl_ledger.csv"))
bank = pd.read_csv(os.path.join(DATA_DIR, "bank_statement.csv"))

AMOUNT_TOLERANCE = 0.001  # exact match required; anything else is an exception
DATE_TOLERANCE_DAYS = 0   # business rule: settlement date must match exactly.
                          # Raise this to e.g. 1 if your business tolerates
                          # next-day settlement lag - document why either way.


def match_ledgers(gl: pd.DataFrame, bank: pd.DataFrame):
    """
    Deterministic matching, on purpose no LLM here.
    A GL row is 'matched' only if there is exactly one bank row with the
    same ref, AND the amount agrees within tolerance, AND the date agrees
    within DATE_TOLERANCE_DAYS. Anything else - zero candidates, multiple
    candidates, amount mismatch, or date drift - becomes an exception that
    gets handed to the investigator agent later.
    """
    matched = []
    exceptions = []

    gl = gl.copy()
    bank = bank.copy()
    gl["date"] = pd.to_datetime(gl["date"])
    bank["date"] = pd.to_datetime(bank["date"])

    for _, gl_row in gl.iterrows():
        candidates = bank[bank["ref"] == gl_row["ref"]]

        if len(candidates) == 0:
            exceptions.append({
                "txn_id": gl_row["txn_id"],
                "reason": "no_bank_match_found",
                "gl_row": gl_row.to_dict(),
                "bank_candidates": [],
            })
            continue

        amount_ok = (candidates["amount"] - gl_row["amount"]).abs() < AMOUNT_TOLERANCE
        date_ok = (candidates["date"] - gl_row["date"]).abs() <= pd.Timedelta(days=DATE_TOLERANCE_DAYS)
        exact = candidates[amount_ok & date_ok]

        if len(exact) == 1 and len(candidates) == 1:
            matched.append(gl_row["txn_id"])
        else:
            if len(candidates) == 1 and not amount_ok.iloc[0] and not date_ok.iloc[0]:
                reason = "amount_and_date_mismatch"
            elif len(candidates) == 1 and not amount_ok.iloc[0]:
                reason = "amount_mismatch"
            elif len(candidates) == 1 and not date_ok.iloc[0]:
                reason = "date_mismatch"
            else:
                reason = "multiple_candidates"
            exceptions.append({
                "txn_id": gl_row["txn_id"],
                "reason": reason,
                "gl_row": gl_row.to_dict(),
                "bank_candidates": candidates.to_dict("records"),
            })

    # Bank rows with a ref that never appears in GL at all (e.g. pure duplicates)
    gl_refs = set(gl["ref"])
    for _, bank_row in bank.iterrows():
        if bank_row["ref"] not in gl_refs:
            exceptions.append({
                "txn_id": f"bank_only_{bank_row['txn_id']}",
                "reason": "bank_row_not_in_gl",
                "gl_row": None,
                "bank_candidates": [bank_row.to_dict()],
            })

    return matched, exceptions


if __name__ == "__main__":
    matched, exceptions = match_ledgers(gl, bank)

    print(f"Auto-matched (clean, deterministic): {len(matched)} / {len(gl)}")
    print(f"Sent to exception queue: {len(exceptions)}")
    print()
    print("Exception queue (this is ALL an LLM will ever see):")
    for e in exceptions:
        print(f"  txn_id={e['txn_id']:>12}  reason={e['reason']}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    exceptions_path = os.path.join(OUTPUT_DIR, "exceptions.json")
    with open(exceptions_path, "w") as f:
        json.dump(exceptions, f, indent=2, default=str)
    print(f"\nSaved full exception details -> {exceptions_path}")
