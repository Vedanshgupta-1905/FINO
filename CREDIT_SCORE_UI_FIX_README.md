# FINO V2.1 — Credit Score UI Fix

This patch makes the entered credit score visible in the eligibility results, rather than only appearing in hidden explanatory notes.

## Why score 888 still showed one mismatch

For a salaried applicant earning ₹45,000/month, the annual income is ₹5,40,000. HSBC Live+ publishes a salaried minimum of ₹6,00,000/year, so an income mismatch remains even for a credit score of 888. Source: https://www.hsbc.bank.in/credit-cards/products/live-plus/

The credit score has **no verified issuer-specific minimum cutoff** in this app; it must not be used to declare guaranteed approval or reject every user below a guessed number. The credit-score section therefore gives a descriptive indicator, separately from the public age/income requirements.

## Install in existing FINO_Sea_Green

1. Back up your existing `app.py` and `fino/cards.py`.
2. Replace `app.py` with the supplied `app.py`.
3. Replace `fino/cards.py` with the supplied `fino/cards.py`.
4. Keep your `.env`, MySQL settings, ML models, and database unchanged.
5. Run `python -m streamlit run app.py`.
6. Navigate to Credit Card Advisor > Eligibility Check, select **I know my credit score**, enter 888 and **click Check public criteria for 8 cards**. Streamlit forms calculate on submission, not while typing.

## Behavior

- **888:** strong credit-score indicator, but HSBC income mismatch still displays at ₹45k/month.
- **720:** generally good indicator.
- **620:** potential credit-profile concern; not automatic rejection.
- **Score checkbox unchecked:** public criteria only.
- Shows exact published criteria failing and the bank's source for verification.

Nothing in this patch sends credit scores to the MySQL database. This is an educational screen, not underwriting advice.
