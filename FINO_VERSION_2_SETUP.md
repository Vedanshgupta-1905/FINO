# FINO Version 2 — Dynamic Indian Credit Card Catalog

This is an **update to the working FINO sea-green, mobile-responsive app**, not a new project. Your manually entered expenses, budgets, saved card names, saved ML models and eight detailed reward calculations remain untouched.

## What is new

- **Credit Card Advisor → 🌏 All Indian Cards**: Search/filter cards by issuer, type, availability, fees, and source quality; view terms, exclusions, eligibility, issuer links and field-level source status.
- **Credit Card Advisor → 🗓️ Card Updates**: Dated public notices/fee/reward revisions, with links to sources and their effective dates.
- **MySQL**: new tables `card_catalog_v2`, `card_changes_v2`, and `card_sync_runs_v2`. Nothing deletes or alters existing `manual_transactions`, `budget_settings` or `owned_cards`.
- **Sync button** downloads the current open dataset and change history (requires local internet and MySQL).
- **Offline fallback**: download `cards.csv` / `changes.csv` and upload them in the V2 tab.
- **Daily local scheduler** can be configured separately on Windows.

### Upstream data and license

Data source: **India Card Catalog, m16s.in (Saurabh Garg)**, https://m16s.in/data/ — **CC BY 4.0**; adapted for FINO's MySQL browser and change log.

The site listed **743 cards from 40 issuers in its 23 Nov 2026 published snapshot**. Live totals can change. Individual fields are labelled as issuer-backed, unverified, or missing in the upstream data. Card logos are **not** included in this project.

**Important:** A live catalog is NOT equivalent to live issuer approval or guaranteed cashback. Upstream source dates, verification labels, rules and offers can be stale, and issuers can revise terms. The original eight-card reward calculator remains curated and independent. V2 does **not** claim reliable purchase-level reward calculations for every catalog card. The updated catalog/change feed does **not** automatically rewrite the original 8 card reward algorithms.

## Option A — Complete updated project (easiest in a new folder)

1. Back up your working FINO project and your `.env` file first.
2. Extract `FINO_Version_2_Complete.zip` to a folder such as `G:\FINO_Sea_Green`.
3. VS Code → **Open Folder**, select the extracted `FINO_Sea_Green` directory.
4. Copy your **existing working `.env`** to the new folder. Do not share it or push it to GitHub.
5. Open the VS Code PowerShell terminal and run:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python -m streamlit run app.py
   ```

6. Open `http://localhost:8501`, then **Credit Card Advisor → All Indian Cards → Sync catalog + changes**. A working local MySQL Server and internet connection are required. The initial sync imports the full currently published catalog; ZIP does not bundle the live source dataset.
7. Use **Card Updates** to inspect current change records.

## Option B — Update your existing working FINO (recommended if already configured)

Stop Streamlit (`Ctrl+C`) and back up your working `app.py`. Extract `FINO_Version_2_PATCH.zip` and copy these files into the SAME relative paths inside your existing project:

| Patch file | Project location |
| --- | --- |
| `app.py` | `G:\FINO_Sea_Green\app.py` (or your actual project directory) |
| `fino/card_catalog_v2.py` | `...\fino\card_catalog_v2.py` |
| `fino/card_catalog_ui_v2.py` | `...\fino\card_catalog_ui_v2.py` |
| `scripts/sync_card_catalog.py` | `...\scripts\sync_card_catalog.py` |
| `scripts/run_daily_card_sync.bat` | `...\scripts\run_daily_card_sync.bat` |
| `requirements.txt` | project root (adds `requests`) |

No need to replace `fino/cards.py`, `fino/database.py`, your original `models/` or `.env`. Patch is based on the **latest FINO mobile-responsive full edition**. If your own app.py has other local edits, use the complete project in a NEW folder rather than overwriting your edits.

Run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## How the card sync works

You can sync from inside FINO or in the terminal:

```powershell
python scripts\sync_card_catalog.py --online
```

Or use files you downloaded yourself from https://m16s.in/data/:

```powershell
python scripts\sync_card_catalog.py --cards "G:\Downloads\cards.csv" --changes "G:\Downloads\changes.csv"
```

The command validates the CSVs before database changes, upserts by card ID, keeps earlier rows if a card disappears from an upstream snapshot, records changed fields via record hashes, and imports dated changes. It doesn't delete existing card records on a sync failure. The two upstream files use CC BY 4.0 and require attribution, which appears in the UI.

## Optional: daily updates on Windows

**Nothing is scheduled automatically just by installing the ZIP.** For daily unattended checks on your **own Windows PC**:

1. Press `Win + R`, enter `taskschd.msc`, press Enter.
2. Create Basic Task → name **FINO Credit Card Catalog Sync** → Trigger **Daily**, e.g., 8:00 AM.
3. Action **Start a program** → Browse to `...\FINO_Sea_Green\scripts\run_daily_card_sync.bat`.
4. Finish. Keep the PC **powered on**, MySQL **running**, and internet **available** at the scheduled time.
5. You can manually double-click the `.bat` file to run a one-time sync. To verify, check the **Last local sync** card on FINO's All Indian Cards tab.

The scheduler checks the public source, **not a bank API**. It doesn't automatically adjudicate ambiguous merchant cashback eligibility or apply source changes to the eight-card reward algorithms. Recheck issuer sources for decisions. On a future cloud deployment, move the scheduler to a trusted server environment and secure the app with authentication.

## Troubleshooting

- **No catalog results:** Run the first sync; the 743-card dataset cannot be bundled as an always-current file.
- **Online sync error:** Confirm your internet allows `https://m16s.in/data/cards.csv` and `https://m16s.in/data/changes.csv`, or download them manually and import them in the UI.
- **Access denied to MySQL:** Use the same working `.env` as your old version. MySQL must allow `CREATE TABLE` in database `fino`.
- **Cards show unknown fees:** The source has missing values. FINO deliberately does not convert missing fees to ₹0.
- **Reward checker still shows 8 cards:** This is intentional. Those eight have detailed rule-by-rule calculators; newly imported cards are browsable and comparable by published terms, not automatically supported by the purchase reward engine.

## Verification in the build environment

- **56 Python tests passed**, including the original 46 tests and 10 new CSV/sync tests.
- **Live internet download, Windows MySQL connection and the actual Streamlit page in your PC browser were not verified** in this build environment. Please perform one local sync and test the interface before any demonstration or deployment.
