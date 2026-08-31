import os
import random
import pandas as pd
from faker import Faker

random.seed(42)
fake = Faker()
Faker.seed(42)

N = 200
NUM_EXCEPTIONS = 10

# 1. Build the "true" GL ledger
rows = []
for i in range(N):
    amount = round(random.uniform(50, 5000), 2)
    date = fake.date_between(start_date="-30d", end_date="today")
    ref = f"TXN{1000 + i}"
    rows.append({"txn_id": i, "amount": amount, "date": str(date), "ref": ref})
gl = pd.DataFrame(rows)

# 2. Bank statement starts as a copy, then we inject known exceptions
bank = gl.copy()
bank["exception_type"] = "none"  # ground truth label, NOT given to the agent

exception_ids = random.sample(range(N), NUM_EXCEPTIONS)
drop_ids = []

for idx in exception_ids:
    kind = random.choice(["amount_mismatch", "missing", "duplicate", "date_shift"])
    if kind == "amount_mismatch":
        delta = random.choice([-0.01, 5.00, -5.00, 12.50])
        bank.loc[idx, "amount"] = round(bank.loc[idx, "amount"] + delta, 2)
        bank.loc[idx, "exception_type"] = "amount_mismatch"
    elif kind == "missing":
        drop_ids.append(idx)  # will remove after loop
        gl.loc[idx, "exception_type_truth"] = "missing_from_bank"
    elif kind == "duplicate":
        dup = bank.loc[idx].copy()
        dup["txn_id"] = f"{idx}_dup"
        dup["exception_type"] = "duplicate"
        bank = pd.concat([bank, pd.DataFrame([dup])], ignore_index=True)
        bank.loc[idx, "exception_type"] = "duplicate"
    elif kind == "date_shift":
        new_date = pd.to_datetime(bank.loc[idx, "date"]) + pd.Timedelta(days=2)
        bank.loc[idx, "date"] = str(new_date.date())
        bank.loc[idx, "exception_type"] = "date_shift"

# Track ground truth on the GL side too (for missing rows)
gl["exception_type_truth"] = "none"
for idx in exception_ids:
    if idx in drop_ids:
        gl.loc[idx, "exception_type_truth"] = "missing_from_bank"
    else:
        gl.loc[idx, "exception_type_truth"] = bank.loc[idx, "exception_type"]

# Now actually drop the "missing" rows from the bank statement
bank = bank[~bank["txn_id"].isin(drop_ids)].reset_index(drop=True)

# Save: agent-facing files WITHOUT the ground truth column,
# and a separate ground_truth.csv you keep for scoring only.
gl_agent = gl.drop(columns=["exception_type_truth"])
bank_agent = bank.drop(columns=["exception_type"])

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(DATA_DIR, exist_ok=True)

gl_agent.to_csv(os.path.join(DATA_DIR, "gl_ledger.csv"), index=False)
bank_agent.to_csv(os.path.join(DATA_DIR, "bank_statement.csv"), index=False)
gl[["txn_id", "exception_type_truth"]].to_csv(os.path.join(DATA_DIR, "ground_truth.csv"), index=False)

print(f"GL ledger: {len(gl_agent)} rows -> data/gl_ledger.csv")
print(f"Bank statement: {len(bank_agent)} rows -> data/bank_statement.csv")
print(f"Injected {NUM_EXCEPTIONS} exceptions, ground truth saved -> data/ground_truth.csv")
print()
print("Exception breakdown:")
print(gl[gl.exception_type_truth != "none"][["txn_id", "amount", "exception_type_truth"]])
