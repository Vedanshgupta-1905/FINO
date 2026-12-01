# FINO V2.2: upload to GitHub

This package uses the current local FINO V2.2 source, including the live credit-score assessment update. The uploader preserves the existing main branch history and commits files in six feature-focused stages, with real timestamps. It never changes author or commit timestamps artificially.

Double-click `Upload_FINOV2_To_GitHub.bat` or run from PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Upload_FINOV2_To_GitHub.ps1
```

Git for Windows and GitHub authentication must already be available. The script clones `https://github.com/Vedanshgupta-1905/FINO.git` into an isolated `FINO_GitHub` folder next to the uploader and pushes the new commits to `main`. If `FINO_GitHub` already exists and is dirty, the script stops rather than overwriting uncommitted work.

Privacy: do not put `.env`, `secrets.toml`, raw bank statements, real personal transactions, database dumps, card numbers, bank login details, or private credentials in this package. `.env.example` uses placeholders, and included models are the previously supplied demonstration models, not audited real-world models.

If GitHub push returns authentication errors, sign into GitHub in your local credential manager and retry. Inspect with `git status` and `git log --oneline` in `FINO_GitHub`.
