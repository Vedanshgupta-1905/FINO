"""
Generates a sample credit card transactions CSV so you can build and test
the whole pipeline (cleaning -> classification -> forecasting -> dashboard)
before your real Kaggle dataset is downloaded and cleaned.

Run:
    python src/generate_sample_data.py
Output:
    data/raw/sample_transactions.csv
"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

np.random.seed(42)

# 7 expense categories with a few representative merchants + description snippets each.
# This mirrors the structure you'll get after remapping the real dataset's
# 14 native categories down to these 7 (see Section 3 / C1 of the SRS).
CATEGORY_MERCHANTS = {
    "Food":          ["Zomato", "Swiggy", "Dominos", "Local Cafe", "Big Bazaar Grocery"],
    "Travel":        ["Uber", "Ola Cabs", "IndiGo Airlines", "IRCTC", "Shell Petrol Pump"],
    "Shopping":      ["Amazon", "Flipkart", "Myntra", "Reliance Trends", "Decathlon"],
    "Bills":         ["BSES Electricity", "Airtel Postpaid", "Jio Fiber", "LPG Gas Agency", "Water Board"],
    "Healthcare":    ["Apollo Pharmacy", "Practo Consult", "City Hospital", "Cult Fit"],
    "Education":     ["Coursera", "Udemy", "College Fee Portal", "Book Store"],
    "Entertainment": ["Netflix", "BookMyShow", "Spotify", "PVR Cinemas", "Steam Games"],
}

CATEGORIES = list(CATEGORY_MERCHANTS.keys())
# roughly matches the imbalance you'd see in a real spend dataset
CATEGORY_WEIGHTS = [0.28, 0.16, 0.18, 0.14, 0.08, 0.06, 0.10]
AMOUNT_RANGE = {
    "Food": (100, 900), "Travel": (150, 4000), "Shopping": (300, 6000),
    "Bills": (400, 3500), "Healthcare": (200, 5000), "Education": (500, 8000),
    "Entertainment": (150, 1200),
}
PAYMENT_METHODS = ["Credit Card", "UPI", "Debit Card"]

def random_description(category, merchant):
    templates = [
        f"{merchant} purchase", f"Payment to {merchant}", f"{merchant} order",
        f"{merchant} - monthly", f"{merchant} txn",
    ]
    return np.random.choice(templates)

def generate(n_customers=15, months=6, avg_txn_per_month=25, out_path="data/raw/sample_transactions.csv"):
    rows = []
    start_date = datetime(2026, 3, 1)
    txn_id = 1
    for cust_idx in range(1, n_customers + 1):
        customer_id = f"CUST_{cust_idx:05d}"
        for m in range(months):
            month_start = start_date + timedelta(days=30 * m)
            n_txn = np.random.poisson(avg_txn_per_month)
            for _ in range(n_txn):
                category = np.random.choice(CATEGORIES, p=CATEGORY_WEIGHTS)
                merchant = np.random.choice(CATEGORY_MERCHANTS[category])
                lo, hi = AMOUNT_RANGE[category]
                amount = round(np.random.uniform(lo, hi), 2)
                day_offset = np.random.randint(0, 28)
                txn_date = month_start + timedelta(days=int(day_offset))
                rows.append({
                    "transaction_id": f"TXN{txn_id:07d}",
                    "customer_id": customer_id,
                    "transaction_date": txn_date.strftime("%Y-%m-%d"),
                    "merchant_name": merchant,
                    "transaction_description": random_description(category, merchant),
                    "transaction_amount": amount,
                    "payment_method": np.random.choice(PAYMENT_METHODS),
                    "location": np.random.choice(["Delhi", "Mumbai", "Bengaluru", "Pune", "Noida"]),
                    "expense_category": category,   # ground-truth label, used only for training/eval
                })
                txn_id += 1

    # Sprinkle a few messy rows on purpose, like a real dataset would have,
    # so your cleaning step (Section 5 of the build guide) has something real to do.
    df = pd.DataFrame(rows)
    messy_idx = np.random.choice(df.index, size=int(0.03 * len(df)), replace=False)
    df.loc[messy_idx, "merchant_name"] = df.loc[messy_idx, "merchant_name"].str.upper()
    empty_idx = np.random.choice(df.index, size=int(0.01 * len(df)), replace=False)
    df.loc[empty_idx, "transaction_description"] = ""

    df.to_csv(out_path, index=False)
    print(f"Wrote {len(df)} rows to {out_path}")
    return df

if __name__ == "__main__":
    generate()
