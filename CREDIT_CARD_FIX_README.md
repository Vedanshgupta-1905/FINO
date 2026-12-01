# FINO — Credit Card Advisor fix (15 November 2026)

The old `eligibility()` always returned "Bank verification required". This release screens the public rules for the four real Indian credit cards and shows reasons, without inventing a bank approval rate.

## EASIEST INSTALL (recommended): replace only 2 files

In your existing `G:\FINO_RealStatement_Local` project:

1. Stop Streamlit with Ctrl+C.
2. Make backup copies of `app.py` and `fino\cards.py`.
3. From the accompanying PATCH ZIP, copy `app.py` to `G:\FINO_RealStatement_Local\app.py` and `cards.py` to `G:\FINO_RealStatement_Local\fino\cards.py`.
4. Run `python -m streamlit run app.py`.

No MySQL schema migrations, no retraining, and no `.env` changes are required. Existing MySQL records, saved card names, and CSV-only statement upload are preserved.

## What changed

- Proper screen for age, income, employment, optional credit score, and self-employed annual ITR.
- Amazon Pay ICICI: product-specific 21+ and monthly income >= Rs 30,000, invite-only; show that an invitation and issuer approval are still necessary.
- SBI Cashback: issuer's public minimum age 21, salaried/self-employed with stable income; exact cashback-card income floor not published; age maxima differ across SBI pages.
- Axis ACE: Axis general public 18-70 years, monthly income >= Rs 15,000; card-specific rules may apply.
- HDFC Millennia: published FAQs have conflicting age/salaried-income criteria. The result shows the conflict rather than guessing.
- Purchase advice: conservative issuer-style estimates including 2026 SBI caps, Axis Google Pay bills, Amazon Prime and HDFC named merchants. These numbers do not incorporate previously used cap balances or merchant category codes.
- On-screen details identify passed checks, failed checks, unknown checks and official links.
- Your credit-score and income form values are not written to MySQL. Only selected owned-card IDs are stored, just as before.

## Testing

`python -m pytest tests -q`

38 tests passed in the construction environment. Streamlit UI and a live MySQL instance still require a smoke test on your local Windows computer.

## Checked issuer sources (15 November 2026)

- Amazon Pay ICICI product/eligibility: https://www.icici.bank.in/personal-banking/cards/credit-card/amazon-pay-credit-card
- SBI general eligibility: https://www.sbicard.com/en/personal/credit-cards.html
- SBI post-April-2026 caps: https://www.sbicard.com/sbi-card-en/assets/docs/pdf/cashback-revised.pdf
- Axis general eligibility: https://www.axis.bank.in/cards/credit-card
- Axis ACE rewards: https://www.axis.bank.in/cards/credit-card/axis-bank-ace-credit-card
- HDFC Millennia FAQ (higher salaried minimum): https://www.hdfcbank.com/content/bbp/repositories/723fb80a-2dde-42a3-9793-7ae1be57c87f/?path=%2FPersonal%2FPay%2FCards%2FMillennia+Cards%2FCashBack+Credit+Card%2FMillennia-Credit-Card-FAQs.pdf
- HDFC Millennia alternate FAQ (different age/income): https://www.hdfcbank.com/content/api/contentstream-id/723fb80a-2dde-42a3-9793-7ae1be57c87f/081641f7-66ec-4566-aad7-5a2b214146e9

These are public criteria screens only. The issuer decides approvals, and requirements may change. Do not enter PAN, Aadhaar, bank passwords, full credit-card numbers, CVV, or OTP into FINO.
