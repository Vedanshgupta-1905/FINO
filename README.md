# FINO Version 2 — Indian Credit Card Catalog

**Start here:** [FINO_VERSION_2_SETUP.md](FINO_VERSION_2_SETUP.md) for installation, live catalog sync, verification notes, and optional daily Windows Task Scheduler setup.

# FINO — CSV-only Bank Statement Upload

**Bank Statement Analyzer now accepts only `.csv` files.** The upload widget does not show PDF/Excel formats or any PDF password input. The expense classifier, charts, budget and local MySQL features are unchanged.

**Windows install:** Replace your current `G:\FINO_RealStatement_Local\app.py` with the included `app.py`. Then restart Streamlit (`Ctrl+C`, followed by `python -m streamlit run app.py`). Keep your `.env`, `models/`, MySQL data, and `fino/` directory as they are.

**CSV test:** Use `data/bank_debit_credit_example.csv` if you do not have a statement yet. For arbitrary CSVs, map Date, Narration, Debit and Credit columns using the displayed dropdowns.

---

# FINO — Local PC Bank Statement & Expense Tracker

This version uses the **original uploaded saved classifier** (`best_classifier.pkl`, `tfidf_vectorizer.pkl`) and deliberately keeps two workflows **separate**:

1. **Statement Analyzer:** upload a bank statement; detect **debit/outgoing** transactions; categorize and edit labels; create independent monthly, category and merchant charts; export corrected CSV. **Statement data is not saved to MySQL.**
2. **Daily Expense Tracker:** manual Cash / UPI / Card expense entry with Quick Add; separately classify each manually entered transaction; store in **local MySQL**; show separate daily budget and charts.

Card recommendations, profile-based eligibility information, and in-app budget messages are carried forward from the prior demo. No approval probability, bank approval, or automatic outside-app reminders are claimed.

## Quick start (Windows / VS Code)

1. Download ZIP, extract to a new folder (do not delete your old FINO project), then open the extracted `FINO_RealStatement_Local` folder in VS Code.
2. Install **Python 3.11 or 3.12**, **MySQL Community Server 8.x** (keep MySQL service running). Use MySQL Workbench if you prefer GUI.
3. In VS Code terminal (`Ctrl+``):

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` (PowerShell `Copy-Item .env.example .env`). Edit `.env` and enter **your local MySQL password** (never upload `.env`).
5. Start the website:

```powershell
python -m streamlit run app.py
```

6. The browser opens usually at `http://localhost:8501`. Open **Bank Statement Analyzer**. First test the sample files inside `data/`. These are **fictional statements for testing parser behavior**, not training data.
7. For Manual Expenses / Budget / My Cards, MySQL service must be running and the credentials in `.env` must work. The app creates the local `fino` database/tables on first visit (requires CREATE DATABASE permission). Or use `sql/schema.sql` in MySQL Workbench once.

### Real bank statement support

- **CSV and Excel (XLSX/XLS)** with typical Indian bank column names: `Txn Date`, `Date`, `Narration`, `Description`, `Withdrawal Amt.`, `Deposit Amt.`, `Debit`, `Credit`, `Amount`, `Dr/Cr`, etc.
- **Text-based PDF tables**: best-effort, not every bank layout. Passwords accepted only in the current session. **Scanned PDFs/images are not supported**. Banks differ; exporting CSV/Excel is preferred.
- File may have an initial title/preamble. The app finds the header row automatically and offers **manual column mapping** if different.
- Debit/Credit separation is crucial. When sign direction is ambiguous, app warns you to verify amounts and select the correct sign.
- Statement analysis is performed locally and isn't written to the database. The edited CSV downloads to the browser only when you click Download.
- If a bank statement is **password-protected PDF**, provide password in app; do **not** put it in README/code or send the statement publicly.

### Model limitations: please read

Your uploaded `classifier_meta.json` says Macro F1 = **1.0**, but the saved classifier was trained on simple **synthetic merchants**, not representative Indian bank narratives. This is **not real-bank-statement accuracy**.

For practical use, the app uses conservative recognizable-merchant **rules** for names like Zomato, Uber, Amazon, labels these matches separately, and then falls back to your **original TF-IDF + Naive Bayes** model for other transactions. Unknown/uncertain records are marked for review. You can correct categories manually, and export reviewed merchant labels. This does not claim to retrain the model automatically. For honest measured performance, obtain a separate *consented and anonymized* labeled real-statement test set and compute F1 against true labels.

The Next-Month Forecast uses a 3-month average with short histories. With **12+ consecutive calendar months**, it also tests a **Random Forest regressor** on historical monthly amounts using a chronological holdout. It selects RF only if its holdout MAE beats the moving average. It will not pretend a 1-month statement permits a meaningful monthly forecast.

**The input is INR when using an Indian statement. Do not use USD Kaggle totals as INR without conversion.** Credit card reward estimates and public eligibility conditions have limitations and may change; verify current issuer terms.

### Privacy / GitHub

**Do not push real bank statements, login credentials, full card numbers, account numbers, uploaded datasets, `.env` or model files from untrusted sources to public GitHub.** Keep model `.pkl` files locally and only load ones you trust. This project is intended for **single-user local development**; internet login / scheduled notifications / cloud MySQL are not yet implemented.

### Run tests

```powershell
python -m pytest tests -v
```

These test representative artificial bank statement layouts and local prediction logic. They are **not evidence of accuracy on real financial statements**.

### OPTIONAL: actually retrain on labeled real transaction merchants

Once you have **consented, anonymized** transactions and have manually corrected category labels, collect reviewed exports in an offline file `data/private/reviewed_labels.csv` with columns `merchant_name,expense_category`. After you have at least **5 distinct merchants in each of 7 categories**, run:

```powershell
python scripts/retrain_with_reviewed_statements.py data/private/reviewed_labels.csv
```

This evaluates on **held-out merchants** and prints the actual Macro F1; only replaces the old classifier after you type `YES` (backup saved first). This optional retraining uses private data locally, never uploads it, and does not automatically infer true labels from a bank statement. **Do not treat any synthetic F1 as real-statement accuracy.**


## PDF import fix (November 2026)

`fino/statement.py` now has a conservative fallback for text-layer PDFs whose transaction rows are not detected as tables by `pdfplumber`. It handles rows containing **Date, Narration, Amount, Running Balance**, and determines debit vs credit only when the running balance reconciles. It deliberately refuses ambiguous/inconsistent rows instead of inventing expenses. Some bank PDF layouts and all scanned/image PDFs remain unsupported without custom templates/OCR.

Try `data/sample_specimen_bank_32_transactions.csv` (32 transactions, 28 debits totaling Rs 69,405.65; four credits) to verify import independent of PDF formatting. The test CSV transcribes fictional CC0 specimen values published by filedone.ai: https://filedone.ai/sample-files/sample-bank-statement-pdf

To use the patched version, close Streamlit (Ctrl+C), replace the old folder with this project (keep your existing `.env` credentials safely; do not put them in GitHub), and run `python -m streamlit run app.py`.

WARNING: The importer's 28 debit transactions include balance transfers, ATM withdrawals, savings transfers and a credit-card settlement. They are **cash outflows**, not all consumption spending; filtering internal transfers and debt payments remains a separate product enhancement.
