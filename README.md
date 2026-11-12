# FINO — Smart Personal Finance Assistant

FINO is a planned browser-based personal finance platform built with Python, Streamlit and a cloud MySQL-compatible database.

## Planned modules
- Existing ML-based expense categorization and next-month forecasting (to be migrated and verified)
- CSV upload and quick manual expense entry
- Daily spending limits and budget summaries
- Credit-card eligibility *criteria matching* (not actual bank approval probability)
- My Cards / Explore Cards reward recommendations and what-if simulations
- Optional opt-in reminder messages (requires scheduling integration)

## Current status: Sprint 0
This repository contains the initial structure and a placeholder Streamlit app. It does NOT yet include a working login system, database integration, ML model, or live notifications.

## Local run
```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Data privacy
Do not commit real bank statements, user credit scores, credentials, tokens, or database dumps.
