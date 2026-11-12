# Sprint 0 — FINO repository and environment

**Goal:** Prepare the repository for Google Colab development and GitHub version control without removing previous project work.

## Ready at the end of Sprint 0
- GitHub repository renamed from `credit-card-expense-tracker` to `fino` (user account action)
- Project cloned in Google Colab, with the starter folders and files created non-destructively
- Python dependency list and basic Streamlit placeholder app
- Tests run locally / in Colab
- Initial FINO scaffold committed and pushed to GitHub

## Out of scope for Sprint 0
- No trained model is created or migrated yet
- No remote MySQL database is connected
- No login, reminder scheduler, card eligibility or card catalog is implemented yet

## GitHub working method
1. Start with a fresh Colab runtime and clone/pull `main`.
2. Make/edit files **inside the cloned repo**.
3. Check Git status and the diff before committing.
4. Commit and push code; keep secrets in Colab Secrets rather than notebook cells.
5. Colab File → Save a copy in GitHub only saves the notebook; it does not push other project files.

## Privacy
Do not upload real transaction CSVs, passwords, personal credit scores, database files or tokens to GitHub.
