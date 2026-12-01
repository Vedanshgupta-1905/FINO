"""FINO card advice: rule-based issuer-public screening and indicative rewards.

Issuer pages last checked: 2026-11-15. These are public/basic screening rules,
NOT an underwriting model and NOT proof of a customer's actual eligibility.
Keep this catalog up to date as issuers change benefits and underwriting.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Card:
    id: str
    name: str
    bank: str
    annual_fee: str
    url: str
    notes: str


CARDS = [
    Card(
        "sbi_cashback", "CASHBACK SBI Card", "SBI Card",
        "₹999 + applicable taxes; renewal waiver subject to spend conditions",
        "https://www.sbicard.com/en/personal/credit-cards/cashback-sbi-card.html",
        "5% eligible online, 1% eligible offline. Since 1 Apr 2026, ₹2,000 cap for each bucket per statement cycle. Exclusions apply.",
    ),
    Card(
        "amazon_icici", "Amazon Pay ICICI Bank Credit Card", "ICICI Bank",
        "₹0 joining / annual fee",
        "https://www.icici.bank.in/personal-banking/cards/credit-card/amazon-pay-credit-card",
        "5% Amazon.in eligible purchases for Prime (3% non-Prime); 2% on some digital/partner purchases; 1% eligible other. Invitation required for new applicants.",
    ),
    Card(
        "hdfc_millennia", "HDFC Bank Millennia Credit Card", "HDFC Bank",
        "₹1,000 + applicable taxes; annual fee waiver conditions apply",
        "https://www.hdfcbank.com/content/bbp/repositories/723fb80a-2dde-42a3-9793-7ae1be57c87f/?path=%2FPersonal%2FPay%2FCards%2FMillennia+Cards%2FCashBack+Credit+Card%2FTerms-and-Conditions-Millennia-Credit-Card.pdf",
        "5% on ten specified online partners and 1% on eligible others. Each monthly points bucket capped at 1,000; redemption rules apply.",
    ),
    Card(
        "axis_ace", "Axis Bank ACE Credit Card", "Axis Bank",
        "₹499 joining; renewal ₹499 from year 2 (waiver conditions apply)",
        "https://www.axis.bank.in/cards/credit-card/axis-bank-ace-credit-card",
        "5% eligible utilities/recharges through Google Pay, 4% Swiggy/Zomato/Ola, 1.5% other eligible purchases. Caps/exclusions apply.",
    ),
]

ELIGIBILITY_SOURCES = {
    "sbi_cashback": "https://www.sbicard.com/en/personal/credit-cards.html",
    "amazon_icici": "https://www.icici.bank.in/personal-banking/cards/credit-card/amazon-pay-credit-card",
    "hdfc_millennia": "https://www.hdfcbank.com/content/bbp/repositories/723fb80a-2dde-42a3-9793-7ae1be57c87f/?path=%2FPersonal%2FPay%2FCards%2FMillennia+Cards%2FCashBack+Credit+Card%2FMillennia-Credit-Card-FAQs.pdf",
    "axis_ace": "https://www.axis.bank.in/cards/credit-card",
}

HDFC_ALT_SOURCE = (
    "https://www.hdfcbank.com/content/api/contentstream-id/"
    "723fb80a-2dde-42a3-9793-7ae1be57c87f/081641f7-66ec-4566-aad7-5a2b214146e9"
)

HDFC_PARTNERS = {"amazon", "bookmyshow", "cultfit", "flipkart", "myntra", "sonyliv", "swiggy", "tatacliq", "uber", "zomato"}
# Normalise merchant inputs to avoid matching an unrelated site containing a brand name.

def _merchant_key(name):
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def _merchant_match(name, choices):
    value = _merchant_key(name)
    return bool(value) and value in {_merchant_key(item) for item in choices}


def _result(rate=None, reason="", cap_note="", amount=0, max_for_this_purchase=None):
    if rate is None:
        return {"reward": None, "rate": None, "reason": reason, "cap_note": cap_note}
    reward = float(amount) * float(rate) / 100
    if max_for_this_purchase is not None:
        reward = min(reward, max_for_this_purchase)
    return {"reward": round(reward, 2), "rate": float(rate), "reason": reason, "cap_note": cap_note}


def estimate(card_id, amount, merchant, category, channel, prime=False):
    """Indicative reward of ONE transaction; not actual statement-cycle cashback.

    Unknown merchant category code / channel / already-used caps cannot be verified.
    Do not interpret the result as an issuer guarantee.
    """
    amount = float(amount)
    if amount <= 0:
        raise ValueError("Purchase amount must be positive")
    category = str(category).lower().strip()
    channel = str(channel).lower().strip()
    merchant = str(merchant).strip()
    if not merchant:
        return _result(reason="Enter the actual merchant name")
    if card_id not in {c.id for c in CARDS}:
        return _result(reason="Unknown card")

    all_excluded = {"fuel", "insurance", "rent", "government", "jewellery", "railway", "emi"}
    if card_id == "sbi_cashback":
        if category in all_excluded | {"bills", "education", "wallet", "gaming", "tolls"}:
            return _result(reason="SBI excludes this type of spend from cashback")
        if channel == "online":
            return _result(5, "Eligible online card purchase", "Online bucket capped at ₹2,000 per statement cycle; previously used limit unknown", amount, 2000)
        if channel in {"offline", "pos"}:
            return _result(1, "Eligible in-store POS purchase", "Offline bucket capped at ₹2,000 per statement cycle; previously used limit unknown", amount, 2000)
        return _result(reason="Select Online or Offline POS. Google Pay bill payment is not an SBI cashback channel")

    if card_id == "amazon_icici":
        if category in all_excluded | {"wallet"}:
            return _result(reason="Category has card-specific exclusions or differing rewards; no reliable estimate")
        if _merchant_match(merchant, {"amazon", "amazon.in", "amazon india"}) and channel == "online":
            if category in {"digital", "gift card", "digital / gift cards"}:
                return _result(2, "Eligible Amazon digital product or gift card", "Amazon Pay points, not instant cash", amount)
            if category == "bills":
                return _result(reason="Amazon Pay bills/recharge rules vary; use issuer offer terms")
            return _result(5 if prime else 3, "Eligible non-EMI Amazon India purchase", "Prime status at purchase matters; reward as Amazon Pay balance", amount)
        if category == "bills":
            return _result(reason="Bill and Amazon Pay partner reward rules cannot be inferred from merchant name")
        return _result(1, "Eligible other purchase (assuming non-EMI)", "Reward credited as Amazon Pay balance, not instant cash", amount)

    if card_id == "hdfc_millennia":
        if category in all_excluded | {"wallet"}:
            return _result(reason="CashPoints excluded or subject to separate rules; no reliable estimate")
        if category in {"bills", "education", "gaming"}:
            return _result(reason="Bill/education category has channel or MCC restrictions; confirm with HDFC")
        if channel == "online" and _merchant_match(merchant, HDFC_PARTNERS):
            return _result(5, "Eligible non-EMI purchase with listed online partner", "5% CashPoints bucket capped at 1,000 per calendar month; redemption terms apply", amount, 1000)
        if channel in {"online", "offline", "pos"}:
            return _result(1, "Eligible other non-EMI purchase", "1% CashPoints bucket capped at 1,000 per calendar month; redemption terms apply", amount, 1000)
        return _result(reason="Cannot verify reward for this payment channel")

    # Axis ACE: utilities only earn accelerated cashback using an eligible
    # Google Pay payment; general exclusions do not override this exception.
    if category in all_excluded | {"education", "wallet", "gaming", "tolls"}:
        return _result(reason="ACE cashback excluded or otherwise not reliably estimable for this category")
    if category == "bills":
        if channel == "google pay":
            return _result(5, "Eligible utility/recharge paid through Google Pay using ACE", "Accelerated rewards share an issuer-defined statement-cycle cap; remaining cap unknown", amount)
        return _result(reason="ACE utility cashback requires eligible Google Pay payment; other utility spends excluded")
    if channel == "online" and _merchant_match(merchant, {"swiggy", "zomato", "ola"}):
        return _result(4, "Eligible purchase from named partner", "Accelerated reward cap per statement cycle may apply", amount)
    if channel in {"online", "offline", "pos"}:
        return _result(1.5, "Eligible regular purchase", "Check category exclusions and bank transaction MCC", amount)
    return _result(reason="Google Pay alone does not make this a credit-card eligible purchase")


def eligibility_details(card_id, age, monthly_income, employment, credit_score=None,
                        annual_itr=None, indian_citizen=True):
    """Structured, explainable SCREENING against public issuer criteria, not approval.

    Outcomes: 'Published criteria not met', 'Basic criteria matched', or
    'Further verification needed'. One must never infer approval probability.
    """
    age = int(age)
    monthly_income = float(monthly_income)
    employment = str(employment).strip().lower()
    itr = None if annual_itr is None else float(annual_itr)
    credit = None if credit_score is None else int(credit_score)
    passed, failed, unknown, notes = [], [], [], []

    if card_id not in ELIGIBILITY_SOURCES:
        raise ValueError("Unknown card")

    def check(ok, label, fail_label=None):
        (passed if ok else failed).append(label if ok else (fail_label or label))

    if card_id == "amazon_icici":
        check(indian_citizen, "Indian citizen", "Indian citizenship required by this product page")
        check(age >= 21, "Age ≥21", "Age below issuer's 21-year minimum")
        check(employment in {"salaried", "self-employed"}, "Salaried/self-employed", "Product requires salaried or self-employed profile")
        check(monthly_income >= 30000, "Monthly income ≥₹30,000", "Monthly income below ₹30,000 product threshold")
        unknown.append("Invitation on Amazon/issuer platform must be available")
        notes.append("ICICI checks documents, credit history and internal underwriting separately")
    elif card_id == "sbi_cashback":
        # SBI website has contradictory 60/70 upper-age limits; use only
        # a non-conflicting minimum and mark older users for verification.
        check(age >= 21, "Age ≥21", "Age below SBI's published 21-year minimum")
        if age > 60:
            unknown.append("SBI pages differ on maximum age (60 vs 70); confirm for this card")
        elif age <= 60:
            passed.append("Within commonly published age range")
        check(employment in {"salaried", "self-employed"}, "Salaried/self-employed", "SBI publicly lists salaried/self-employed with stable income")
        if monthly_income > 0:
            passed.append("Positive monthly income entered")
        else:
            failed.append("Stable income is required")
        unknown.append("Exact minimum income for CASHBACK SBI Card not published")
        if credit is not None and credit < 750:
            notes.append("SBI mentions score 750–900 as preferred, not a guaranteed product cutoff")
        else:
            notes.append("SBI prefers positive credit history; specific approval cutoff is not public")
    elif card_id == "axis_ace":
        # These are Axis-wide indicative conditions, NOT ACE-specific minima.
        check(18 <= age <= 70, "Age 18–70 (standard Axis applicants)", "Outside standard Axis published 18–70 age range")
        check(monthly_income >= 15000, "Monthly income ≥₹15,000 (Axis general rule)", "Below Axis general ₹15,000/month threshold")
        if employment not in {"salaried", "self-employed"}:
            unknown.append("Issuer must verify regular income from non-standard employment")
        unknown.append("ACE may have additional card-specific rules")
        notes.append("These are bank-wide indicative screens, not an ACE-specific eligibility promise")
    else:  # hdfc_millennia
        check(indian_citizen, "Indian citizen", "Millennia product FAQ describes Indian-national applicants")
        if age < 21:
            failed.append("Both reviewed HDFC FAQs require age ≥21")
        elif employment == "salaried":
            if age > 60:
                failed.append("Over the upper age limit in both reviewed salaried criteria")
            elif age > 40:
                unknown.append("HDFC FAQs conflict on salaried maximum age: 40 vs 60")
            else:
                passed.append("Age within both published salaried ranges")
            if monthly_income <= 25000:
                failed.append("Below both published salaried income limits")
            elif monthly_income <= 35000:
                unknown.append("HDFC FAQs conflict: gross salary >₹25,000 vs >₹35,000")
            else:
                passed.append("Gross monthly salary >₹35,000 meets both published FAQs")
        elif employment == "self-employed":
            if age > 65:
                failed.append("Above both reviewed self-employed maximum ages")
            elif age > 40:
                unknown.append("HDFC FAQs conflict on self-employed maximum age: 40 vs 65")
            else:
                passed.append("Age within both published self-employed ranges")
            if itr is None or itr <= 0:
                unknown.append("Enter actual annual ITR income: both FAQs require ITR >₹6 lakh")
            elif itr <= 600000:
                failed.append("Annual ITR must exceed ₹6 lakh")
            else:
                passed.append("Annual ITR >₹6 lakh meets both published FAQs")
        else:
            unknown.append("HDFC FAQs list salaried and self-employed eligibility; other occupation unverified")
        unknown.append("HDFC documents contain differing conditions; confirm the applicable card variant")
        notes.append("Monthly income is not the same as self-employed annual ITR")

    if failed:
        status = "Published criteria not met"
    elif unknown:
        status = "Further verification needed"
    else:
        status = "Basic criteria matched"
    if credit is not None and credit < 650:
        notes.append("A low credit score may affect the bank's decision; no card-specific cutoff inferred")
    elif credit is not None and credit >= 750:
        notes.append("Score is in a commonly preferred range, but does not guarantee approval")
    return {
        "status": status,
        "passed": passed,
        "failed": failed,
        "unknown": unknown,
        "notes": notes,
        "source": ELIGIBILITY_SOURCES[card_id],
    }


def eligibility(card_id, age, monthly_income, employment, credit_score):
    """Backward-compatible API for older FINO pages/tests."""
    info = eligibility_details(card_id, age, monthly_income, employment, credit_score)
    message = "; ".join(info["failed"] + info["unknown"] + info["notes"])
    return info["status"], message

# ---- Expanded catalog and reward checker (Nov 2026) ----
# Source URLs are issuer-controlled. Reward rates may change after this snapshot.
_PREVIOUS_ESTIMATE = estimate
_PREVIOUS_ELIGIBILITY = eligibility_details

CARDS.extend([
    Card('flipkart_axis', 'Flipkart Axis Bank Credit Card', 'Axis Bank',
         '₹500 + taxes; renewal waiver above ₹3.5 lakh eligible annual spends',
         'https://www.axis.bank.in/cards/credit-card/flipkart-axisbank-credit-card',
         '7.5% Myntra, 5% Flipkart/Cleartrip; ₹4,000 per merchant per statement quarter. 4% preferred partners; 1% other eligible spends.'),
    Card('swiggy_hdfc', 'Swiggy HDFC Bank Credit Card', 'HDFC Bank',
         '₹500 + taxes; renewal waiver on ₹2 lakh eligible annual spends',
         'https://www.hdfcbank.com/personal/pay/cards/credit-cards/swiggy-hdfc-bank-credit-card',
         '10% eligible Swiggy app spends (₹1,500 billing-cycle cap), 5% selected online merchant categories (₹1,500 cap), 1% other eligible spends (₹500 cap).'),
    Card('hsbc_live_plus', 'HSBC Live+ Credit Card', 'HSBC India',
         '₹999 joining and annual; annual fee waiver above ₹2 lakh/year',
         'https://www.hsbc.bank.in/credit-cards/products/live-plus/',
         '10% eligible dining, grocery, food-delivery, selected shopping and utilities; ₹1,200 monthly accelerated cap; 1.5% most other eligible spends.'),
    Card('airtel_axis', 'Airtel Axis Bank Credit Card', 'Axis Bank',
         '₹500 joining; ₹500 renewal (eligible spend waiver >₹2 lakh/year)',
         'https://www.axis.bank.in/cards/credit-card/airtel-axis-bank-credit-card',
         '25% Airtel bills and 10% other utilities via Airtel Thanks, with cashback caps dependent on base cashback; 10% partner wallet value-back up to ₹200/partner/month.'),
])

ELIGIBILITY_SOURCES.update({
    'flipkart_axis': 'https://www.axis.bank.in/cards/credit-card/flipkart-axisbank-credit-card',
    'swiggy_hdfc': 'https://www.hdfcbank.com/personal/pay/cards/credit-cards/swiggy-hdfc-bank-credit-card',
    'hsbc_live_plus': 'https://www.hsbc.bank.in/credit-cards/products/live-plus/',
    'airtel_axis': 'https://www.axis.bank.in/cards/credit-card/airtel-axis-bank-credit-card',
})

CARD_INFO = {
    'sbi_cashback': dict(best_for='General online shopping', waiver='Renewal fee waived on eligible ₹2 lakh annual spend',
        cap='₹2,000 online + ₹2,000 offline per statement cycle', redemption='Cashback credited to SBI card statement',
        exclusions='Utilities, insurance, rent, education, fuel, jewellery, wallets, railways, gaming, tolls, government, EMI',
        highlight='5% online / 1% offline'),
    'amazon_icici': dict(best_for='Amazon shopping (especially Prime)', waiver='Lifetime free',
        cap='No published overall reward cap', redemption='Amazon Pay balance; NOT bank statement credit',
        exclusions='Gold, fuel, rent, taxes, EMI; other category rules apply',
        highlight='5% Prime / 3% non-Prime on eligible Amazon shopping'),
    'hdfc_millennia': dict(best_for='Ten popular online merchants', waiver='See HDFC official page for current fee-waiver terms',
        cap='₹1,000/month partner bucket and ₹1,000/month regular bucket', redemption='HDFC CashPoints; statement redemption conditions apply',
        exclusions='Fuel, government, rent, some EMIs, bill/payment-category restrictions',
        highlight='5% 10 specified partners / 1% eligible other'),
    'axis_ace': dict(best_for='Google Pay bill payments & food delivery', waiver='Renewal ₹499 waiver above ₹2 lakh eligible annual spend',
        cap='Accelerated cashback limits apply; check current statement', redemption='Cashback credited to card statement',
        exclusions='Fuel, education, wallets, rent, insurance, government, gaming, other exclusions',
        highlight='5% Google Pay bills / 4% selected partners / 1.5% other'),
    'flipkart_axis': dict(best_for='Myntra, Flipkart and Cleartrip', waiver='Renewal waiver above ₹3.5 lakh eligible annual spend',
        cap='₹4,000 per merchant per statement quarter for Myntra/Flipkart/Cleartrip', redemption='Cashback credited to card statement',
        exclusions='Utilities/telecom, fuel, education, rent, wallets, government, insurance, jewellery, EMI',
        highlight='7.5% Myntra / 5% Flipkart & Cleartrip / 1% other'),
    'swiggy_hdfc': dict(best_for='Swiggy Food, Instamart and Dineout', waiver='Renewal waiver on ₹2 lakh eligible annual spends',
        cap='10% tier ₹1,500; selected 5% tier ₹1,500; 1% tier ₹500, each billing cycle', redemption='Cashback credited to card statement',
        exclusions='Rent, fuel, insurance, education, government, jewellery, EMI, wallet',
        highlight='10% Swiggy app / 5% selected online / 1% eligible other'),
    'hsbc_live_plus': dict(best_for='Dining, groceries, food delivery', waiver='Annual fee waived if annual spending exceeds ₹2 lakh',
        cap='₹1,200/month on accelerated 10% tier', redemption='Cashback credited to card account',
        exclusions='Fuel, rental/property, insurance, cash withdrawals, repayments, tolls and restricted MCCs',
        highlight='10% select categories / 1.5% eligible other'),
    'airtel_axis': dict(best_for='Airtel mobile/broadband and Airtel Thanks bills', waiver='Renewal waiver above ₹2 lakh qualifying annual spending',
        cap='25% Airtel cap = 2× earned 1% base; 10% utility cap = earned 1% base; partner value-back ₹200 each/month',
        redemption='Bank cashback to statement; partner value-back to respective app wallets',
        exclusions='Many bill types except special Airtel Thanks routes, wallets, education and fuel',
        highlight='25% Airtel / 10% other bills via Airtel Thanks, dynamic caps'),
}

CHANNELS = ['Online', 'Offline', 'Google Pay', 'Amazon Pay', 'Airtel Thanks', 'Swiggy App']
PURCHASE_TYPES = ['Shopping', 'Food', 'Dining', 'Groceries', 'Travel', 'Bills', 'Mobile Recharge',
                  'Healthcare', 'Entertainment', 'Electronics', 'Education', 'Fuel', 'Insurance',
                  'Rent', 'Wallet', 'Government', 'Jewellery', 'Railway', 'EMI', 'Digital / Gift Cards']


def _expanded_reward(card_id, amount, merchant, category, channel, prime=False):
    """Conservative issuer-rules estimate. Not a transaction/MCC verification."""
    if amount <= 0:
        raise ValueError('Purchase amount must be positive')
    cat, ch = str(category).strip().lower(), str(channel).strip().lower()
    mk = _merchant_key(merchant)
    if not mk:
        return _result(reason='Merchant required')
    excluded = {'fuel', 'insurance', 'rent', 'wallet', 'government', 'jewellery', 'railway', 'emi', 'education'}

    if card_id == 'flipkart_axis':
        if cat in excluded | {'bills', 'mobile recharge', 'digital / gift cards'}:
            return _result(reason='Excluded cashback category or gift card/EMI purchase')
        if ch == 'online' and mk in {'myntra', 'myntracom'}:
            return _result(7.5, 'Myntra eligible online purchase',
                           'Max ₹4,000 per statement quarter on Myntra; MID may matter', amount, 4000)
        if ch == 'online' and mk in {'flipkart', 'flipkartcom'}:
            return _result(5, 'Flipkart eligible purchase (not Flipkart Health/gift card)',
                           '₹4,000 per statement quarter for Flipkart; MCC/MID may matter', amount, 4000)
        if ch == 'online' and mk == 'cleartrip':
            return _result(5, 'Cleartrip eligible online purchase', '₹4,000 per statement quarter for Cleartrip', amount, 4000)
        if ch in {'online', 'offline'}:
            return _result(1, 'Other eligible card purchase; changing preferred partners not assumed',
                           'MCC exclusions may apply', amount)
        return _result(reason='Use the card online or at a POS terminal; this wallet/payment route not verified')

    if card_id == 'swiggy_hdfc':
        if cat in excluded | {'mobile recharge', 'bills', 'digital / gift cards'}:
            return _result(reason='Excluded or non-qualifying cashback category')
        if ch == 'swiggy app' and mk in {'swiggy', 'swiggyfood', 'instamart', 'swiggyinstamart', 'dineout', 'swiggydineout'}:
            return _result(10, 'Eligible Swiggy Food/Instamart/Dineout app purchase (exclude wallets/minis)',
                           '₹1,500 per billing cycle; MID/TID confirmation needed', amount, 1500)
        if ch == 'online' and cat in {'shopping', 'electronics', 'entertainment', 'healthcare', 'travel'}:
            # A broad category label does not prove the HDFC merchant MCC.
            return _result(reason='5% depends on selected merchant MCC/MID; cannot infer from broad purchase category')
        if ch in {'online', 'offline', 'swiggy app'}:
            return _result(1, 'Other eligible non-EMI card purchase', '₹500 per billing cycle on base bucket', amount, 500)
        return _result(reason='Only eligible credit-card channels are covered')

    if card_id == 'hsbc_live_plus':
        if cat in excluded | {'railway'}:
            return _result(reason='Issuer excludes this cashback category')
        if ch not in {'online', 'offline', 'google pay'}:
            return _result(reason='Cashback for this wallet/payment route not verified')
        if cat in {'food', 'dining', 'groceries', 'bills', 'mobile recharge'}:
            return _result(10, 'Potentially eligible food/dining/grocery/utility MCC',
                           '10% accelerated bucket capped ₹1,200 per month; MCC/category confirmation required', amount, 1200)
        if cat in {'shopping', 'electronics'}:
            return _result(reason='HSBC 10% shopping category depends on issuer-specific categories/MCCs; verify first')
        return _result(1.5, 'Other eligible card spend', 'Issuer MCC exclusions/conditions apply', amount)

    if card_id == 'airtel_axis':
        if cat in excluded | {'digital / gift cards'}:
            return _result(reason='Excluded reward category')
        if ch == 'airtel thanks' and cat in {'bills', 'mobile recharge'}:
            if mk in {'airtel', 'airtelmobile', 'airtelbroadband', 'airtelwifi', 'airteldth', 'airtelxstream'}:
                return _result(reason='25% Airtel rate, but cap equals 2× base cashback earned in SAME statement month; enter base cashback to calculate')
            return _result(reason='10% Airtel Thanks utility rate, but cap equals base cashback earned in SAME statement month; enter base cashback to calculate')
        if ch == 'online' and mk in {'zomato', 'blinkit', 'district', 'districtmovies'}:
            if mk in {'zomato', 'blinkit'} and amount < 499:
                return _result(reason='Partner value-back requires ₹499 minimum order')
            return _result(10, 'Partner app wallet value-back, NOT bank statement cashback',
                           '₹200 per partner per month; no base cashback for this partner category', amount, 200)
        if cat in {'bills', 'mobile recharge'}:
            return _result(reason='Special utility rewards require qualifying payment via Airtel Thanks')
        if ch in {'online', 'offline'}:
            return _result(1, 'Other eligible purchase; this creates base cashback for Airtel cap',
                           'Airtel accelerated caps are based on earned base cashback', amount)
        return _result(reason='Payment channel not verified for this card')
    return _result(reason='Card not supported')


def estimate(card_id, amount, merchant, category, channel, prime=False):
    """Backward-compatible purchase estimate, also covers the expanded card catalog."""
    try:
        amt = float(amount)
    except (ValueError, TypeError):
        raise ValueError('Purchase amount must be numeric')
    if amt <= 0:
        raise ValueError('Purchase amount must be positive')
    if card_id in {'flipkart_axis', 'swiggy_hdfc', 'hsbc_live_plus', 'airtel_axis'}:
        return _expanded_reward(card_id, amt, merchant, category, channel, prime)
    normalized_category = {'groceries':'Food', 'dining':'Food', 'mobile recharge':'Bills', 'electronics':'Shopping'}.get(str(category).lower(), category)
    if card_id == 'amazon_icici' and str(channel).lower() == 'amazon pay' and str(category).lower() in {'bills','mobile recharge','digital / gift cards'}:
        return _result(2, 'Eligible Amazon Pay bill/recharge/digital transaction',
                       'Amazon Pay balance; confirm issuer partner route and purchase MCC', amt)
    return _PREVIOUS_ESTIMATE(card_id, amt, merchant, normalized_category, channel, prime)


def reward_details(card_id, amount, merchant, category, channel, prime=False,
                   bucket_used=0.0, airtel_base_cashback=None, mcc=None):
    """Includes *remaining* reward-bucket cap; caller supplies cap already used.

    bucket_used represents rupees of cashback consumed in the relevant CURRENT
    statement month/quarter, NOT prior purchase amounts. We cannot read issuers'
    actual consumed reward balances.
    """
    base = estimate(card_id, amount, merchant, category, channel, prime)
    used = max(0.0, float(bucket_used))
    # Selected eligible Swiggy HDFC 5% MCCs, published by HDFC.
    # The issuer still requires valid transaction MID/TID and eligible merchant.
    _swiggy_5pct_mcc = {'5137','5611','5651','5691','5311','5732','5734','5912','7832','4121','5977','5200','5661','5948','8042','5251','5949'}
    mcc_text = str(mcc).strip() if mcc is not None else ''
    if card_id == 'swiggy_hdfc' and mcc_text in _swiggy_5pct_mcc and str(channel).lower() == 'online' and str(category).lower() not in {'fuel','rent','insurance','education','government','jewellery','emi','wallet','bills'}:
        base = _result(5, f'MCC {mcc_text} belongs to a published eligible 5% online category; merchant MID/TID still required',
                       '₹1,500 cap per billing cycle on Swiggy HDFC 5% tier', float(amount), 1500)
    mk, cat, ch = _merchant_key(merchant), str(category).lower(), str(channel).lower()
    cap, bucket, period, kind = None, 'Uncapped/unspecified', '', 'Cashback'
    if card_id == 'sbi_cashback':
        if ch == 'online': cap, bucket, period = 2000, 'SBI online', 'Statement cycle'
        elif ch in {'offline', 'pos'}: cap, bucket, period = 2000, 'SBI offline', 'Statement cycle'
    elif card_id == 'hdfc_millennia':
        if base['reward'] is not None:
            partner = ch == 'online' and _merchant_match(merchant, HDFC_PARTNERS)
            cap, bucket, period = 1000, 'HDFC 5% partners' if partner else 'HDFC 1% others', 'Calendar month'
    elif card_id == 'flipkart_axis' and mk in {'myntra','myntracom','flipkart','flipkartcom','cleartrip'} and ch == 'online':
        cap, bucket, period = 4000, f'Flipkart Axis {mk} partner', 'Statement quarter'
    elif card_id == 'swiggy_hdfc' and base['reward'] is not None:
        cap, period = (1500 if base['rate'] in {5,10} else 500), 'Billing cycle'
        bucket = f'Swiggy HDFC {base["rate"]}% tier'
    elif card_id == 'hsbc_live_plus' and base['reward'] is not None and base['rate'] == 10:
        cap, bucket, period = 1200, 'HSBC accelerated', 'Calendar month'
    elif card_id == 'airtel_axis':
        if ch == 'airtel thanks' and cat in {'bills','mobile recharge'} and airtel_base_cashback is not None:
            value = float(airtel_base_cashback)
            if value >= 0:
                is_airtel = mk in {'airtel','airtelmobile','airtelbroadband','airtelwifi','airteldth','airtelxstream'}
                rate, cap = (25, value * 2) if is_airtel else (10, value)
                bucket, period = 'Airtel telecom' if is_airtel else 'Airtel utilities', 'Statement month'
                base = _result(rate, 'Airtel Thanks eligible payment; cap depends on actual base cashback',
                               'Bank statement settlement and category exclusions still apply', float(amount))
        elif base['reward'] is not None and base['rate'] == 10:
            cap, bucket, period = 200, f'{mk} wallet offer', 'Calendar month'
            kind = 'Partner app wallet value-back'
    if card_id == 'amazon_icici':
        kind = 'Amazon Pay balance'
    elif card_id == 'hdfc_millennia':
        kind = 'CashPoints (redemption rules apply)'
    elif card_id == 'airtel_axis' and base['reward'] is not None and base['rate'] == 10 and ch == 'online':
        kind = 'Partner app wallet value-back'
    value = base['reward']
    if value is not None and cap is not None:
        value = round(min(value, max(0, cap-used)), 2)
    return {**base, 'reward':value, 'bucket':bucket, 'cap':cap, 'used':used,
            'remaining':max(0,cap-used) if cap is not None else None,
            'period':period, 'reward_kind':kind, 'source':next(c.url for c in CARDS if c.id==card_id)}


def eligibility_details(card_id, age, monthly_income, employment, credit_score=None,
                        annual_itr=None, indian_citizen=True):
    if card_id not in {'flipkart_axis','swiggy_hdfc','hsbc_live_plus','airtel_axis'}:
        return _PREVIOUS_ELIGIBILITY(card_id,age,monthly_income,employment,credit_score,annual_itr,indian_citizen)
    age, monthly_income = int(age), float(monthly_income)
    employment = str(employment).lower().strip()
    passed,failed,unknown,notes = [], [], [], []
    if card_id in {'flipkart_axis','airtel_axis'}:
        if 18 <= age <= 70: passed.append('Issuer age screening: 18–70')
        else: failed.append('Outside published 18–70 age range')
        unknown.append('Residency and card-specific underwriting/documentation require issuer verification')
        unknown.append('Product-specific minimum income not reliably published')
    elif card_id == 'hsbc_live_plus':
        is_salaried = employment == 'salaried'
        is_self = employment == 'self-employed'
        if is_salaried or is_self:
            if (18 if is_salaried else 25) <= age <= 65:
                passed.append('HSBC employment-specific age criterion met')
            else:
                failed.append('HSBC age rule: salaried 18–65, self-employed 25–65')
            minimum = 600000 if is_salaried else 1200000
            annual_income = monthly_income * 12
            if annual_income >= minimum:
                passed.append(f'Annualised entered monthly income meets public ₹{minimum:,} threshold')
            else:
                failed.append(f'Annualised income below HSBC public ₹{minimum:,} threshold')
        else:
            unknown.append('HSBC publication lists salaried/self-employed; other employment requires issuer confirmation')
        unknown.append('HSBC requires residency in a served city and Indian residency; city not collected here')
    else:  # Swiggy HDFC
        unknown.append('Card-specific minimum age/income must be verified with current HDFC product requirements')
        unknown.append('KYC, existing HDFC relationship and internal credit underwriting not verified')
    if credit_score is not None:
        notes.append('Entered credit score is NOT an issuer-approved card-specific cutoff or guarantee')
    if not indian_citizen:
        unknown.append('Citizenship/residency status requires issuer verification')
    return {'status':'Published criteria not met' if failed else 'Further verification needed',
            'passed':passed,'failed':failed,'unknown':unknown,'notes':notes,
            'source':ELIGIBILITY_SOURCES[card_id]}


# ---- Credit-score transparency (FINO V2.1) ----
# These labels explain the submitted credit profile; they are not individual
# issuer cutoffs or predicted probabilities of approval.
def credit_profile_assessment(credit_score):
    """Human-readable credit score indicator, explicitly separate from bank rules.

    750+ is commonly considered favourable, but a score alone cannot determine
    eligibility. Source: https://www.cibil.com/faq/understand-your-credit-score-and-report
    """
    if credit_score is None:
        return {
            "score": None, "label": "Credit score not provided", "level": "unknown",
            "explanation": "Bank credit-history assessment remains unknown."
        }
    value = int(credit_score)
    if not 300 <= value <= 900:
        raise ValueError("CIBIL score must be between 300 and 900")
    if value >= 750:
        label, level = "Strong credit-score indicator", "strong"
        explanation = "A score above 750 is generally favourable; age, income and the bank's own checks still apply."
    elif value >= 700:
        label, level = "Generally good credit-score indicator", "good"
        explanation = "A score above 700 is generally considered good; issuer-specific requirements still apply."
    elif value >= 650:
        label, level = "Credit profile needs additional review", "review"
        explanation = "The bank may assess credit history more closely; this is not a rejection threshold."
    else:
        label, level = "Potential credit-profile concern", "caution"
        explanation = "A lower score may affect underwriting, but FINO cannot determine a bank's outcome."
    return {"score": value, "label": label, "level": level, "explanation": explanation}


_ELIGIBILITY_WITH_PUBLIC_RULES = eligibility_details

def eligibility_details(card_id, age, monthly_income, employment, credit_score=None,
                        annual_itr=None, indian_citizen=True):
    """Public bank criteria + transparent score indicator, not an approval model."""
    result = _ELIGIBILITY_WITH_PUBLIC_RULES(
        card_id, age, monthly_income, employment, credit_score,
        annual_itr=annual_itr, indian_citizen=indian_citizen,
    )
    return {**result, "credit_profile": credit_profile_assessment(credit_score)}
