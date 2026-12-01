# FINO — Expanded Credit Card Advisor (15 Nov 2026)

This **two-file patch** adds 4 more real cards and a more detailed rewards comparison without changing existing expense models, CSV-only statement imports, budget screens, MySQL schema or stored data.

## Install on Windows (your existing project)

1. Stop the FINO terminal (`Ctrl + C`).
2. Back up your current `G:\FINO_RealStatement_Local\app.py` and `G:\FINO_RealStatement_Local\fino\cards.py`.
3. From the PATCH ZIP, copy `app.py` to `G:\FINO_RealStatement_Local\app.py`.
4. Copy `cards.py` to `G:\FINO_RealStatement_Local\fino\cards.py`.
5. In PowerShell in that directory run:

   `python -m streamlit run app.py`

No database migrations, model retraining, extra packages or `.env` changes are needed. The existing 4 saved card IDs remain valid.

## New advisor screens

- **My Cards:** save only card names to local MySQL; no sensitive card credentials.
- **Reward Checker:** input merchant, amount, purchase category, payment route, Prime membership, optional merchant MCC, cashback already used in that particular card bucket, and optional Airtel base cashback. Compare 8 real cards with bar chart, reward amount, rate, cap/bucket, benefit type, exclusions, issuer sources.
- **My Expense Rewards:** evaluate saved manual expenses whose payment method is `Credit Card`; these are transaction-by-transaction previews, not actual statement cashback. You must choose the assumed card and channel. The preview does not mix uploaded bank statement rows or save any credit card number. Export reward checks to CSV.
- **Eligibility Check:** show public rules and unknown conditions for all 8 cards (not approval likelihood).
- **Explore 8 Cards:** filter by bank or search, see fees, fee waivers, reward caps, exclusions, redemption type, intended category and issuer pages.

## Card coverage

1. CASHBACK SBI Card (5% eligible online, 1% offline, each ₹2,000 statement-cycle cap since Apr 2026)
2. Amazon Pay ICICI Bank Card (Prime/non-Prime on Amazon; Amazon Pay balance)
3. HDFC Millennia (10 merchant partners; capped CashPoints)
4. Axis ACE (Google Pay bills and partner purchases)
5. Flipkart Axis Bank (Myntra 7.5%; Flipkart/Cleartrip 5%; quarterly caps)
6. Swiggy HDFC (10% eligible Swiggy app; 5% selected MCC online; base 1%; separate caps)
7. HSBC Live+ (2026 product page: 10% eligible categories capped ₹1,200/month; 1.5% eligible other)
8. Airtel Axis (2026 rules: Airtel Thanks accelerated cashback caps linked to base cashback earned)

## Example tests

- Merchant `Myntra`, ₹3,000, category `Shopping`, route `Online`: Flipkart Axis's *headline* 7.5% reward gives ₹225 if the issuer recognizes the qualifying merchant and the ₹4,000 quarter cap is unused.
- Merchant `Swiggy`, ₹1,500, category `Food`, route `Swiggy App`: Swiggy HDFC *headline* 10% tier gives ₹150 if the transaction qualifies and the tier has room.
- Merchant `Airtel`, ₹1,000, category `Bills`, route `Airtel Thanks`, **known current statement base cashback** ₹50: 25% headline cashback is limited to 2×₹50 = ₹100, assuming cap is unused.
- Merchant `Zomato`, ₹1,500, category `Food`, route `Online`: HSBC Live+'s *current public* accelerated tier estimates ₹150 before already-used cap and MCC verification.

## Important accuracy limitations

This is a **local educational adviser, not a bank rewards feed**. Merchant MCC/MID/TID and rewards already accrued at the bank may differ from entered values. Card-specific statement-cycle dates and promotional offer changes are not automatically synchronized. If terms require unavailable information, the calculator returns **Unknown** rather than a false cashback. “Best” means *highest calculable indicative rupee value for this one purchase*, not necessarily the cheapest card after annual fees, taxes, interest or reward-redemption constraints.

Airtel's linked cap requires entering genuine base cashback earned for the same statement month. Value-back in Blinkit/Zomato/District app wallets is not cash credited to the bank statement. Statement credit, CashPoints and Amazon Pay balance have different uses.

## Source sites (official issuer pages)

- https://www.sbicard.com/sbi-card-en/assets/docs/pdf/cashback-revised.pdf
- https://www.icici.bank.in/personal-banking/cards/credit-card/amazon-pay-credit-card/faqs
- https://www.hdfcbank.com/content/api/contentstream-id/723fb80a-2dde-42a3-9793-7ae1be57c87f/5d94cc09-80b7-4073-8c9f-22fad88054f0
- https://www.axis.bank.in/cards/credit-card/axis-bank-ace-credit-card
- https://www.axis.bank.in/docs/default-source/default-document-library/cashback-tncs---final.pdf
- https://www.hdfcbank.com/content/bbp/repositories/723fb80a-2dde-42a3-9793-7ae1be57c87f/?path=%2FPersonal%2FPay%2FCards%2FCredit+Card%2FCredit+Card+Landing+Page%2FCredit+Cards%2FSwiggy+HDFC+Bank+Credit+Card%2FT-and-C-Swiggy-HDFC-Bank-Credit-Card.pdf
- https://www.hsbc.bank.in/credit-cards/products/live-plus/
- https://www.axis.bank.in/docs/default-source/default-document-library/terms-and-conditions-for-airtel-cbcc-cvp.pdf

## Tests

Against the complete local project, 46 pytest checks passed in the build environment, with scikit-learn model version warnings from the original pickle files. The browser UI and actual MySQL instance were **not** available to smoke test there; run on your Windows machine. Original model files are unchanged.
