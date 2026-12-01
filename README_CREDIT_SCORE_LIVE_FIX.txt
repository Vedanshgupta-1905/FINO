FINO V2.2 - Credit Score Live Results Fix

WHAT WAS WRONG
The old Streamlit form required pressing Submit, and the displayed card totals
were only about published income/age criteria. They were not credit-score
approval checks. As a result, the same 7/1 count appeared for any score.

WHAT CHANGED
- Credit-score input now auto-updates results (no Submit required).
- A visible credit-profile section shows the exact entered score, general score
  indicator, and progress along the 300-900 credit score scale.
- The card-by-card explanation reflects strong/good/review/caution tiers.
- Published bank age/income/citizenship checks remain separate (and therefore
  the number of publicly verified mismatches may stay the same).
- No fake card-specific CIBIL minimum or approval probability is inferred.
- The rest of FINO V2, CSV statements, MySQL, and expense data remain unchanged.

INSTALL (EXISTING FINO PROJECT)
1. Stop Streamlit in your terminal (Ctrl + C).
2. Back up your existing app.py.
3. Replace the app.py in your project's ROOT (the folder alongside requirements.txt)
   with the supplied app.py.
4. Start the app:
   python -m streamlit run app.py
5. On Credit Card Advisor > Eligibility Check, click "I know my credit score".
   Try 888, then 720, then 620. You should see strong/good/caution indicator
   and explanatory text change automatically. The 7/1 income criteria figures
   can legitimately remain unchanged.

TROUBLESHOOTING
If you still see the old "Check public criteria for 8 cards" submit button,
you are running the old app.py or a different FINO project folder. Check
Streamlit's starting folder and fully restart the server (Ctrl+C).

NOTES
No data is uploaded to a bank; this educational prototype does not predict
approval. Streamlit browser rendering was not validated here. Existing Python
backend automated tests: 60 passed, with scikit-learn version warnings.
