# FINO — Smart Personal Finance Assistant

FINO is a local-first personal finance prototype built with **Python, Streamlit, MySQL, pandas, Plotly, and scikit-learn**. It combines expense tracking, bank-statement analysis, an ML-assisted category classifier, and an Indian credit-card comparison/advisor.

> **Scope:** This is a student project/prototype, not a bank, a lender, or a credit-approval service. Financial and reward information should be verified with the relevant issuer.

## Features

- **Daily Expense Tracker:** Enter Cash / UPI / Card expenses, save them in a local MySQL database, review history, set a daily budget, and see in-app reminders.
- **Bank Statement Analyzer:** Import **CSV** statements, map date/description/amount columns, distinguish debits and credits, review suggested expense categories, explore charts, and export a corrected CSV. Uploaded statement data is **not** added to the manual-expense MySQL history.
- **ML-assisted classification:** Recognizable-merchant rules with a TF-IDF + Naive Bayes fallback. Uncertain results can be reviewed and corrected manually.
- **Spending analytics and forecasting:** Monthly/category views; a moving-average baseline for shorter histories and a Random Forest comparison where enough monthly history exists.
- **Credit Card Advisor:** Reward illustrations and published age/income criteria for **8 curated cards**, with credit-score *indicators* shown separately from verified issuer rules. No guaranteed approval, bank-specific inferred score cutoff, or verified approval probability.
- **Dynamic Indian card catalog:** Browse and optionally sync additional Indian card information and change records from the open dataset at [m16s.in/data](https://m16s.in/data/). Catalog coverage does not mean FINO has verified reward calculations for every listed card.
- **Responsive UI:** Sea-green and white Streamlit layout, mobile-friendly styling, splash/greeting interface, and in-app budget notices.

## Requirements

- Python 3.11 or 3.12 (recommended)
- Local MySQL Server 8.x for expense history, budgets, saved cards, and imported card catalog
- Windows PowerShell or another terminal; internet only for dependency installation / optional online catalog syncing

## Run locally

Clone the repository and enter its folder:

```powershell
git clone https://github.com/Vedanshgupta-1905/FINO.git
cd FINO
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a **local** configuration file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` with your **own** MySQL credentials. Do **not** commit this file. Start the MySQL service, then launch FINO:

```powershell
python -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501). The app initializes the local `fino` database and its tables if your database user has the necessary permissions; `sql/schema.sql` is also included as a reference. Statement analysis can work separately from stored MySQL transactions.

On Windows you may also use `run_fino.bat` from the repository root.

## Project layout

```text
app.py                         Main Streamlit application
fino/                          Active Python modules (ML, statements, analytics,
                               credit cards, dynamic catalog, MySQL)
assets/styles.css              App styling
models/                        Trusted demonstration classifier, TF-IDF,
                               and classifier metadata
data/                          Fictional/sample CSVs for verification
sql/schema.sql                 MySQL schema reference
scripts/                       Catalog synchronization and optional ML retraining
tests/                         Automated regression tests
.streamlit/config.toml         Streamlit configuration
requirements.txt               Python dependencies
.env.example                   Safe local configuration template
```

The current app runs from **`app.py` and `fino/`**, not the earlier Sprint 0 or legacy source folders.

## CSV statement import

The **UI intentionally offers CSV-only upload**. Use the two sample bank CSVs in `data/` to test date/description/debit/credit mappings. Some internal parsing utilities have experimental text-PDF support, but **PDF/Excel are not exposed as upload options in this UI**. Banks use different export formats; verify column mapping and debit/credit direction before interpreting the results.

`data/sample_specimen_bank_32_transactions.csv` remains in the repository for a parsing regression test. All committed sample records are examples, not private bank data.

## Dynamic card catalog

In FINO, visit **Credit Card Advisor → All Indian Cards**, then use the online sync option while **MySQL and internet access** are available. The catalog can also be updated from the command line:

```powershell
python scripts/sync_card_catalog.py --online
```

For an offline import, download `cards.csv` and optionally `changes.csv` from the source dataset and use the UI import option, or run:

```powershell
python scripts/sync_card_catalog.py --cards "C:\path\cards.csv" --changes "C:\path\changes.csv"
```

Optional Windows daily sync: point Task Scheduler at `scripts/run_daily_card_sync.bat`. Scheduling requires your **PC to be on**, local **MySQL running**, and an internet connection; there is no hosted background service.

**Data attribution:** India Card Catalog by Saurabh Garg at [m16s.in](https://m16s.in/data/), available under **CC BY 4.0**. Catalog content and issuer rules may change; verify important facts against the actual card issuer.

## Credit score and eligibility

FINO shows a credit-score *profile indicator* independently of the 8 curated cards' published criteria (such as age and income). Changing a score may update the profile assessment without changing the number of published age/income mismatches. A high score cannot override an unmet published income requirement, and a preliminary check is not an issuer approval decision. FINO does not store the entered credit-score profile in MySQL.

## Model limitations

The bundled TF-IDF / Naive Bayes classifier is a **demonstration model trained on simplified, synthetic merchant examples**. Its classifier metadata's reported F1 is **not** evidence of performance on representative real bank statements. Manually review predicted categories. For trustworthy performance reporting, obtain consented/anonymized labeled transactions and evaluate against held-out true labels.

Optional local retraining with reviewed labels:

```powershell
python scripts/retrain_with_reviewed_statements.py data/private/reviewed_labels.csv
```

The reviewed-label file is private and excluded from Git. Retraining creates a backup and requires confirmation; use only trusted model artifacts because loading `.pkl` / joblib files can execute code.

Forecasting is an estimate, not financial advice. Cashback rates, eligibility criteria, spending caps, MCC exclusions and promotional offers can change.

## Tests

```powershell
python -m pytest tests -v
```

Tests cover sample statement parsing, credit-card rules, catalog behavior and project structure. Passing tests **does not verify a live bank connection, external card data, or real-world ML accuracy**. Test the Streamlit interface and MySQL connection locally before a demonstration.

## Security and deployment notes

- **Never commit** `.env`, real transaction data, personal account/card numbers, bank statements, passwords, access tokens or untrusted ML models.
- The project is built for **single-user local use**. It has **no multi-user login**, no hosted banking integration, and no scheduled external email/push delivery.
- To view the app on a phone on a trusted private Wi-Fi network, run Streamlit on the LAN and open your PC's private IP and port 8501 from the phone. Do not expose the development server to the public internet.
