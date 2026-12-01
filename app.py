"""FINO: two independent expense tracks, shared original classifier, local MySQL.

Run: python -m streamlit run app.py
"""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from fino.analytics import monthly_totals, forecast_next_month_ml
from fino.cards import CARDS, reward_details, CARD_INFO, CHANNELS, PURCHASE_TYPES, eligibility_details, credit_profile_assessment, ELIGIBILITY_SOURCES, HDFC_ALT_SOURCE
from fino.ml import CATEGORIES, ExpenseModel
from fino.statement import read_statement, load_statement_table, normalize_statement, auto_column_map
from fino import database as db
from fino.card_catalog_ui_v2 import render_catalog_tab, render_changes_tab

st.set_page_config(
    page_title="FINO | Smart Personal Finance",
    page_icon="💳", layout="wide", initial_sidebar_state="auto"
)
ROOT = Path(__file__).resolve().parent
CAT_OPTIONS = CATEGORIES + ["Uncategorized", "Other (type manually)"]
PAY_OPTIONS = ["UPI", "Cash", "Credit Card", "Debit Card", "Net Banking", "Other (type manually)"]


def load_styles():
    """Local CSS: no external CDN, safe on a Windows PC without internet."""
    css_path = ROOT / "assets" / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


load_styles()


def indian_now():
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def greeting():
    hour = indian_now().hour
    if hour < 12:
        return "Good morning", "☀️"
    if hour < 17:
        return "Good afternoon", "🌤️"
    return "Good evening", "🌙"


def goto_page(label):
    st.session_state["fino_nav"] = label


def add_footer():
    st.markdown(
        '<div class="fino-footer">FINO · Smart Personal Finance Assistant · Local prototype · '
        'Bank statements are analyzed separately from manual MySQL records</div>',
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner="Loading your original expense classifier...")
def model_loader():
    return ExpenseModel()


def rupees(num):
    return f"₹{float(num):,.2f}"


def responsive_metrics(items, *, dialog=False):
    """Responsive statistic tiles: full numbers on phones, without Streamlit metric ellipsis.

    Only renders labels/values, never transaction data. Data is escaped before HTML output.
    """
    group_class = "fino-metrics fino-metrics-dialog" if dialog else "fino-metrics"
    cells = []
    for label, value in items:
        label_text = escape(str(label))
        value_text = escape(str(value))
        cells.append(
            f'<div class="fino-metric" role="group" aria-label="{label_text}: {value_text}">'
            f'<div class="fino-metric-label">{label_text}</div>'
            f'<div class="fino-metric-value">{value_text}</div></div>'
        )
    st.markdown(
        f'<div class="{group_class}" style="--fino-metric-cols:{len(cells)}">'
        + "".join(cells) + "</div>",
        unsafe_allow_html=True,
    )


def app_title(title, subtitle):
    """Consistent, accessible section header across all five pages."""
    st.markdown(
        '<div class="fino-page-head">'
        '<div class="fino-eyebrow">FINO / Personal finance workspace</div>'
        f'<h1>{escape(title)}</h1><p>{escape(subtitle)}</p>'
        '</div>',
        unsafe_allow_html=True,
    )


def polish_figure(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#325b55", size=12),
        title_font=dict(size=17, color="#163f38"),
        margin=dict(t=58, b=45, l=28, r=22),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="rgba(32,126,111,.15)", zeroline=False)
    return fig


def charts(df, prefix, date_col="transaction_date", amount_col="transaction_amount"):
    """Dedicated charts for each page; datasets are never combined here."""
    if df.empty:
        st.info("No transactions to visualize yet.")
        return
    responsive_metrics([
        ("Transactions", len(df)),
        ("Total expense", rupees(df[amount_col].sum())),
        ("Average expense", rupees(df[amount_col].mean())),
    ])
    month = monthly_totals(df, date_col, amount_col)
    line = px.line(month, x="month", y="amount", markers=True,
                   title=f"{prefix}: Monthly spending trend")
    line.update_traces(line=dict(color="#1ca98b", width=3), marker=dict(size=8, color="#68cdb4"))
    st.plotly_chart(polish_figure(line), use_container_width=True)
    left, right = st.columns(2)
    groups = df.groupby("expense_category", as_index=False)[amount_col].sum()
    with left:
        pie = px.pie(groups, names="expense_category", values=amount_col,
                     title=f"{prefix}: Category breakdown",
                     color_discrete_sequence=["#26ac92", "#75d4ba", "#a2dccf", "#45a8a2", "#e3b36c", "#90b2b0", "#9ecba9"])
        pie.update_traces(hole=.36, textinfo="percent", textposition="inside")
        st.plotly_chart(polish_figure(pie), use_container_width=True)
    merchants = df.groupby("merchant_name", as_index=False)[amount_col].sum().nlargest(10, amount_col)
    with right:
        bar = px.bar(merchants, x=amount_col, y="merchant_name", orientation="h",
                     title=f"{prefix}: Top merchants")
        bar.update_traces(marker_color="#34b69c")
        bar.update_layout(yaxis=dict(categoryorder="total ascending"))
        st.plotly_chart(polish_figure(bar), use_container_width=True)
    projection = forecast_next_month_ml(df, date_col, amount_col)
    if projection:
        st.info(f"Next-month forecast ({projection['month']}): {rupees(projection['value'])}. "
                f"Method: {projection['method']}. Complete months of transaction history: {projection['history_months']}.")
        if projection.get("backtest_mae") is not None:
            st.caption(f"Chronological holdout MAE: Random Forest {rupees(projection['backtest_mae'])}; "
                       f"3-month average {rupees(projection['baseline_mae'])}. These figures apply only to this uploaded history.")
    else:
        st.caption("Forecast unavailable: need transactions in at least 2 distinct months within the last 3 calendar months.")


def render_statement(model):
    app_title("📄 Bank Statement Analyzer", "Separate statement analysis. This upload is NEVER mixed into your Daily Expense Tracker or MySQL.")
    st.markdown('<div class="fino-strip">📤 <b>CSV-only upload</b> · Verify debit/credit column mapping · Review ML category suggestions · Explore charts and forecasts.</div>', unsafe_allow_html=True)
    st.caption("Bank statements contain sensitive information. Only use your own statement; this prototype processes it in memory and does not save it to the MySQL database.")
    uploader = st.file_uploader("Upload bank statement (CSV only)", type=["csv"], key="statement_file")
    if uploader is None:
        with st.expander("Try representative bank-style test files (not real customer data)"):
            for name in ["bank_debit_credit_example.csv", "bank_signed_amount_example.csv"]:
                p = ROOT / "data" / name
                st.download_button(name, p.read_bytes(), name, "text/csv", key=name)
        return
    if not uploader.name.lower().endswith(".csv"):
        st.error("Only .csv bank statements are supported. Please export your statement as CSV.")
        return
    try:
        raw = load_statement_table(uploader.getvalue(), uploader.name)
    except Exception as exc:
        st.error(f"Unable to open statement: {exc}")
        return
    if raw.empty:
        st.error("No rows were extracted from this file.")
        return
    st.markdown("#### Match bank columns")
    st.caption("FINO tries to identify the columns. Please verify them before analysing, especially Debit and Credit.")
    options = ["(None)"] + [str(c) for c in raw.columns]
    defaults = auto_column_map(raw.columns)
    selected = {}
    left,right = st.columns(2)
    with left:
        for key,label in [("date","Date"),("description","Narration / Description"),("merchant","Merchant (optional)")]:
            current = str(defaults.get(key) or "(None)")
            selected[key] = st.selectbox(label, options, index=options.index(current) if current in options else 0, key="map_"+key)
    with right:
        for key,label in [("debit","Debit / Withdrawal column"),("credit","Credit / Deposit column"),("amount","Single Amount column"),("type","Debit/Credit type indicator")]:
            current=str(defaults.get(key) or "(None)")
            selected[key]=st.selectbox(label,options,index=options.index(current) if current in options else 0,key="map_"+key)
    date_order=st.selectbox("Statement date format",["DMY","MDY"],help="DMY: 25/10/2026; MDY: 10/25/2026")
    signed_mode=st.selectbox("For single Amount column, which sign represents expenses?",
                             ["auto","negative_debit","positive_debit"],
                             format_func=lambda x:{"auto":"Automatic (review amounts)","negative_debit":"Negative = expense", "positive_debit":"Positive = expense"}[x])
    with st.expander("Preview first five raw rows to verify column mapping"):
        st.dataframe(raw.head(),use_container_width=True,hide_index=True)
    if not st.button("Analyse bank statement", type="primary") and 'statement_result' not in st.session_state:
        return
    try:
        # Do not reuse a previous file's result after a new upload.
        import hashlib
        fingerprint=hashlib.sha256(uploader.getvalue()).hexdigest()+str(selected)+signed_mode+date_order
        if st.session_state.get('statement_fingerprint') != fingerprint:
            normalized, summary = normalize_statement(raw, mapping=selected, date_order=date_order, signed_mode=signed_mode)
            classified=model.predict_frame(normalized)
            st.session_state.statement_result=classified
            st.session_state.statement_summary=summary
            st.session_state.statement_fingerprint=fingerprint
        edit_source=st.session_state.statement_result
        summary=st.session_state.statement_summary
    except Exception as exc:
        st.error(f"Statement validation failed: {exc}")
        return
    if summary['direction_uncertain']:
        st.warning("IMPORTANT: Debit/credit direction could not be confirmed. Check the amounts before trusting the expense totals. Select the correct sign option if needed.")
    responsive_metrics([
        ("Expenses identified", summary['expenses']),
        ("Credits/non-expenses excluded", summary['credits_ignored']),
        ("Other rows skipped", summary['invalid_ignored']),
    ])
    st.warning("Original Naive Bayes model was trained on synthetic merchants. Keyword matches and ML guesses are marked separately. Review labels before interpreting charts.")
    st.markdown('<div class="fino-section-head">Review classified statement</div>', unsafe_allow_html=True)
    st.caption("Edit expense_category to correct mistakes. Statement edits stay in this analysis session; manual MySQL history stays separate.")
    editable=st.data_editor(edit_source, disabled=[c for c in edit_source.columns if c != 'expense_category'],
        column_config={'expense_category':st.column_config.SelectboxColumn('Category',options=CATEGORIES+['Uncategorized'])},
        use_container_width=True,hide_index=True,key='statement_edit_'+st.session_state.statement_fingerprint[:12])
    st.download_button("Download corrected statement CSV",editable.to_csv(index=False).encode('utf-8-sig'),
                       file_name="fino_statement_classified.csv",mime="text/csv")
    st.markdown('<div class="fino-section-head">Statement-only visualizations & forecast</div>', unsafe_allow_html=True)
    charts(editable,"Bank Statement")
    with st.expander("Create reviewed labels for future model retraining"):
        from fino.ml import redact_training_export
        st.warning("Export only after correcting categories. Please inspect it for personal identifiers before sharing or using it for training.")
        reviewed=redact_training_export(editable)
        st.download_button("Download reviewed merchant labels",reviewed.to_csv(index=False).encode('utf-8-sig'),
                           file_name="fino_reviewed_labels.csv",mime="text/csv")


def transaction_form(model, popup=False):
    with st.form("quick_entry" if popup else "manual_entry", clear_on_submit=True):
        a, b = st.columns(2)
        with a:
            merchant = st.text_input("Merchant / shop name")
            amount = st.number_input("Amount (₹)", min_value=0.0, step=10.0)
            txdate = st.date_input("Date", value=date.today())
        with b:
            description = st.text_input("Description (optional)")
            category_choice = st.selectbox("Category", ["Auto (ML)"] + CAT_OPTIONS)
            payment_choice = st.selectbox("Payment", PAY_OPTIONS)
        manual_cat = st.text_input("Or type a custom category (optional; overrides selection)")
        manual_payment = st.text_input("Or type a custom payment method (optional; overrides selection)")
        submitted = st.form_submit_button("Save to MySQL", type="primary", use_container_width=True)
    if not submitted:
        return
    if not merchant.strip() or amount <= 0:
        st.error("Merchant aur positive amount required hain.")
        return
    if category_choice == "Other (type manually)" and not manual_cat.strip():
        st.error("Custom category enter karo.")
        return
    if payment_choice == "Other (type manually)" and not manual_payment.strip():
        st.error("Custom payment method enter karo.")
        return
    predicted, confidence, warning = model.predict(merchant, description)
    # Only alert when a NEW transaction crosses the 80% or 100% daily limit.
    previous_spent = None
    daily_limit = None
    if txdate == indian_now().date():
        try:
            daily_limit = float(db.get_budget())
            previous_rows = db.list_transactions()
            previous_spent = float(previous_rows.loc[
                previous_rows["transaction_date"].dt.date == indian_now().date(),
                "transaction_amount",
            ].sum()) if not previous_rows.empty else 0.0
        except Exception:
            pass  # Normal transaction save still works if reminder lookup fails.
    final_cat = manual_cat.strip() or (predicted if category_choice == "Auto (ML)" else category_choice)
    final_payment = manual_payment.strip() or payment_choice
    try:
        db.add_transaction(txdate, merchant.strip(), description.strip(), amount, final_cat,
                           predicted, confidence, final_payment)
    except Exception as exc:
        st.error(f"MySQL save failed: {exc}")
        return
    if daily_limit and previous_spent is not None:
        new_spent = previous_spent + amount
        just_crossed = any(previous_spent < threshold <= new_spent
                           for threshold in (daily_limit * 0.8, daily_limit))
        if just_crossed:
            st.session_state["fino_pending_budget_popup"] = True
            st.session_state["fino_saved_confirmation"] = f"Saved {rupees(amount)} · {final_cat}"
            st.rerun()  # Closes Quick Add if open, then opens one reminder dialog.
    st.success(f"Saved {rupees(amount)} • Category: {final_cat} (ML suggested {predicted}, confidence {confidence:.1%}).")
    if warning:
        st.warning("Low confidence — category manually verify karna better hai.")
    # Refresh dashboard without hiding message; streamlit reruns on next user action.


@st.dialog("➕ Quick Add Expense")
def quick_add(model):
    transaction_form(model, popup=True)


def render_manual(model):
    app_title("💰 Daily Expense Tracker", "Your manual transactions live in local MySQL. Nothing is copied from statement uploads.")
    if st.session_state.pop("fino_pending_budget_popup", False):
        confirmation = st.session_state.pop("fino_saved_confirmation", "Expense saved")
        st.toast(confirmation, icon="✅")
        snapshot = home_metrics()
        reminders_dialog(snapshot["limit"], snapshot["spent"])
    if st.button("➕ Quick Add Expense", type="primary"):
        quick_add(model)
    with st.expander("Full expense entry form", expanded=True):
        transaction_form(model)
    try:
        df = db.list_transactions()
    except Exception as exc:
        st.error(f"MySQL read failed: {exc}")
        return
    st.markdown('<div class="fino-section-head">Today’s budget snapshot</div>', unsafe_allow_html=True)
    budget = db.get_budget()
    today_df = df[df["transaction_date"].dt.date == indian_now().date()]
    spent = float(today_df["transaction_amount"].sum())
    left = budget - spent
    responsive_metrics([
        ("Daily limit", rupees(budget)),
        ("Today spent", rupees(spent)),
        ("Remaining today", rupees(left)),
    ])
    if budget > 0:
        st.progress(min(max(spent / budget, 0), 1.0), text=f"Budget used: {spent / budget:.1%}")
    if left < 0:
        st.warning(f"You've exceeded the daily limit by {rupees(-left)}.")
    elif indian_now().hour < 12:
        st.success(f"Good morning! Today's available budget is {rupees(left)}.")
    else:
        st.info(f"Today's budget remaining: {rupees(left)}. Spent {rupees(spent)} so far.")
    if df.empty:
        st.info("No manual expenses yet. Add your first expense to see spending charts and history.")
        return
    st.divider()
    st.subheader("Daily transactions only — separate charts")
    charts(df, "Manual", date_col="transaction_date", amount_col="transaction_amount")
    st.subheader("My transaction history")
    st.caption("Edit category only and click Save corrections. Actual stored records will be updated in MySQL.")
    view = df.copy()
    # Avoid editing model's original prediction; only user-corrected category changes.
    editable = st.data_editor(view, disabled=[c for c in view.columns if c != "expense_category"],
                              column_config={"expense_category": st.column_config.TextColumn("Category")},
                              use_container_width=True, hide_index=True, key="daily_data_editor")
    if st.button("Save category corrections"):
        before = dict(zip(view["id"], view["expense_category"]))
        changes = [(int(row.id), str(row.expense_category).strip()) for row in editable.itertuples()
                   if str(row.expense_category).strip() and before.get(row.id) != row.expense_category]
        for id_, category in changes:
            db.update_category(id_, category)
        st.success(f"Saved {len(changes)} correction(s) to MySQL.")
        st.rerun()
    with st.expander("Delete a mistaken manual entry"):
        id_ = st.selectbox("Transaction ID", options=df["id"].astype(int).tolist(), key="delete_txn")
        if st.button("Delete selected transaction"):
            db.delete_transaction(id_)
            st.rerun()


def render_budget():
    app_title("⏰ Budget & Reminders", "Set a daily spending limit and check your remaining budget in real time.")
    current = db.get_budget()
    with st.form("budget_update"):
        limit = st.number_input("Daily limit (₹)", min_value=1.0, value=float(current), step=50.0)
        if st.form_submit_button("Save daily budget", type="primary"):
            db.save_budget(limit)
            st.success("Daily limit saved in MySQL")
    df = db.list_transactions()
    today_df = df[df["transaction_date"].dt.date == indian_now().date()] if not df.empty else df
    spent = float(today_df["transaction_amount"].sum()) if not df.empty else 0.0
    daily_budget = db.get_budget()
    remain = daily_budget - spent
    responsive_metrics([
        ("Daily limit", rupees(daily_budget)),
        ("Spent today", rupees(spent)),
        ("Remaining", rupees(remain)),
    ])
    if daily_budget > 0:
        st.progress(min(max(spent / daily_budget, 0), 1.0), text=f"Today's limit used: {spent / daily_budget:.1%}")
    st.markdown('<div class="fino-section-head">Your smart reminders</div>', unsafe_allow_html=True)
    st.markdown('<div class="fino-strip">🔔 Open your daily spending reminders in a popup at any time.</div>', unsafe_allow_html=True)
    if st.button("🔔 Show my reminders", type="primary", key="budget_page_reminder"):
        reminders_dialog(daily_budget, spent)
    st.caption("Reminders are shown inside FINO. Automatic scheduled email or push delivery is not configured.")


def render_cards():
    app_title('💳 Smart Credit Card Advisor', '8 detailed reward calculators + live-sync Indian card catalog • Fees • Offers • Eligibility')
    st.caption('Issuer information checked 15 Nov 2026. Estimates depend on card networks, merchant codes, statement period and issuer verification. Never enter card numbers, CVV, OTP or PIN.')
    tabs = st.tabs(['My Cards', '🧮 Reward Checker', '📋 My Expense Rewards', 'Eligibility Check', '📚 Detailed 8 Cards', '🌏 All Indian Cards', '🗓️ Card Updates'])
    try:
        stored = db.owned_cards()
    except Exception as exc:
        stored = set()
        st.warning(f'MySQL is not available for saved card selections: {exc}. You can still explore all cards and compare rewards.')
    ids = [card.id for card in CARDS]
    names = {card.id: card.name for card in CARDS}

    with tabs[0]:
        st.subheader('Your credit cards')
        st.write('Select the cards you already own. FINO saves **only card names**, never account numbers.')
        selected = st.multiselect('Cards in my wallet', ids, default=[cid for cid in ids if cid in stored], format_func=lambda cid: names[cid])
        if st.button('Save my cards', key='save_owned_cards', type='primary'):
            try:
                db.set_owned_cards(selected)
                st.success('Saved your card choices in local MySQL.')
                st.rerun()
            except Exception as exc:
                st.error(f'Could not save cards: {exc}')
        if stored:
            for card in CARDS:
                if card.id in stored:
                    info = CARD_INFO[card.id]
                    with st.expander(f'{card.name} — {info["highlight"]}'):
                        st.write(f'**Best for:** {info["best_for"]}')
                        st.write(f'**Cashback cap:** {info["cap"]}')
                        st.write(f'**Redeem as:** {info["redemption"]}')
                        st.link_button('Official terms', card.url)
        st.info('Use the **Reward Checker** for an actual purchase or **My Expense Rewards** for manually entered credit-card expenses.')

    with tabs[1]:
        st.subheader('Compare rewards on a purchase')
        st.write('Check what different cards might earn **before making a purchase**. The estimate is not guaranteed.')
        mode = st.radio('Compare', ['All 8 listed cards', 'Only cards I own'], horizontal=True, key='reward_scope')
        with st.form('detailed_reward_form'):
            left, right = st.columns(2)
            with left:
                merchant = st.text_input('Merchant / platform', 'Zomato', help='Examples: Amazon, Zomato, Myntra, Flipkart, Airtel')
                amount = st.number_input('Purchase amount (₹)', min_value=1.0, value=1500.0, step=100.0)
                category = st.selectbox('What are you buying?', PURCHASE_TYPES, index=1)
            with right:
                channel = st.selectbox('Where is the card used?', CHANNELS, help='Do NOT select Google Pay for a normal UPI transfer. The underlying credit card must be used on an eligible route.')
                prime = st.checkbox('Amazon Prime member (for Amazon Pay ICICI)', value=False)
                mcc = st.text_input('Merchant MCC (optional, 4 digits)', max_chars=4, help='Only enter if visible on your bank/card statement; helps check HDFC Swiggy 5% online MCC rules.')
                known_cap = st.checkbox('I know the cashback already used in the relevant cap bucket', value=False)
                already = st.number_input('Already used cashback in this bucket (₹)', min_value=0.0, value=0.0, step=100.0, disabled=not known_cap)
                known_airtel = st.checkbox('I know my Airtel Axis base 1% cashback this statement month')
                airtel_base = st.number_input('Airtel Axis base cashback earned (₹)', min_value=0.0, value=0.0, step=10.0, disabled=not known_airtel)
            run = st.form_submit_button('Compare reward estimates', type='primary')
        if run:
            candidate_cards = [card for card in CARDS if mode == 'All 8 listed cards' or card.id in stored]
            if not candidate_cards:
                st.warning('Choose at least one card in My Cards first, or select All 8 listed cards.')
            else:
                rows = []
                for card in candidate_cards:
                    details = reward_details(card.id, amount, merchant, category, channel, prime,
                                             bucket_used=already if known_cap else 0,
                                             airtel_base_cashback=airtel_base if known_airtel else None,
                                             mcc=mcc if len(mcc)==4 and mcc.isdigit() else None)
                    rows.append({'Card':card.name, 'Reward ₹':details['reward'], 'Rate %':details['rate'],
                                 'Reward type':details['reward_kind'], 'Bucket':details['bucket'],
                                 'Cap / period':f"₹{details['cap']:,.0f} / {details['period']}" if details['cap'] is not None else 'Not specified / uncapped',
                                 'Reason or restriction':details['reason'], 'Extra conditions':details['cap_note'],
                                 'Official card URL':card.url})
                result = pd.DataFrame(rows).sort_values('Reward ₹', ascending=False, na_position='last')
                known = result.dropna(subset=['Reward ₹'])
                if not known.empty:
                    top = known.iloc[0]
                    responsive_metrics([
                        ('Highest estimated reward', rupees(top['Reward ₹'])),
                        ('Highest estimated rate', f"{top['Rate %']:g}%"),
                        ('Comparable reward estimates', f'{len(known)} / {len(result)}'),
                    ])
                    st.success(f"For this purchase, **{top['Card']}** shows the highest calculable reward: **{rupees(top['Reward ₹'])}** ({top['Reward type']}).")
                    fig = px.bar(known.sort_values('Reward ₹'), x='Reward ₹', y='Card', orientation='h', title='Estimated reward comparison')
                    st.plotly_chart(polish_figure(fig), use_container_width=True)
                else:
                    st.warning('Issuer rules need more details to safely estimate the rewards for this purchase.')
                st.dataframe(result.drop(columns=['Official card URL']), use_container_width=True, hide_index=True)
                with st.expander('What these calculations do and do not include', expanded=True):
                    st.write('✅ Stated issuer reward rates, common category exclusions and selected per-bucket caps.')
                    st.write('❔ Actual transaction MCC, merchant partner ID, current issuer balance/cap already consumed, EMI status, refunds and offer eligibility cannot be checked by FINO.')
                    st.write('⚠️ Annual card fees, taxes, interest charges and conversion/redemption limits are not deducted. Different reward types (Amazon Pay balance, wallet value-back and statement cashback) are **not interchangeable**.')
                    st.write('The “already used” field is applied **independently to each card’s relevant bucket** and may not reflect the real balance. Quarter-based caps must consider the whole issuer-defined statement quarter.')

    with tabs[2]:
        st.subheader('Check rewards for your own manually entered expenses')
        st.write('This section uses only transactions already entered in **Daily Expense Tracker** and marked Credit Card. CSV bank-statement imports are not mixed in.')
        try:
            history = db.list_transactions()
        except Exception as exc:
            history = pd.DataFrame()
            st.warning(f'Connect local MySQL to read manual expense history: {exc}')
        if history.empty:
            st.info('No saved manual expenses yet. Enter expenses in Daily Expense Tracker to use this section.')
        else:
            card_tx = history[history['payment_method'].astype(str).str.lower() == 'credit card'].copy()
            if card_tx.empty:
                st.info('No manual transactions marked Credit Card. Cash/UPI/debit transactions are excluded.')
            else:
                choices = [c.id for c in CARDS]
                current = st.selectbox('Which card did you use for these transactions?', choices,
                                       index=0, format_func=lambda cid:names[cid])
                route = st.selectbox('Assumed purchase route for selected transactions', CHANNELS,
                                     help='Daily tracker does not save each card payment route; one common route is assumed for this preview.')
                st.caption('IMPORTANT: If purchases used multiple cards or different payment routes, this screen cannot allocate cashback accurately. Verify original receipts and issuer statement.')
                if st.button('Estimate rewards on my credit-card expenses', type='primary'):
                    previews=[]
                    for _, trans in card_tx.iterrows():
                        r=reward_details(current, trans['transaction_amount'], trans['merchant_name'],
                                         trans['expense_category'], route)
                        previews.append({'Date':str(trans['transaction_date'])[:10], 'Merchant':trans['merchant_name'],
                                         'Amount ₹':float(trans['transaction_amount']), 'Category':trans['expense_category'],
                                         'Estimated reward ₹':r['reward'], 'Explanation':r['reason']})
                    frame=pd.DataFrame(previews)
                    # Do not sum potentially overlapping capped rewards as a validated actual amount.
                    st.dataframe(frame, use_container_width=True, hide_index=True)
                    st.caption('Reward figures are uncapped per-transaction estimates (where known); billing-cycle caps shared across transactions are NOT reconciled. Do not total these as actual cashback received.')
                    st.download_button('Download reward checks as CSV', data=frame.to_csv(index=False).encode('utf-8'),
                                       file_name='fino_reward_checks.csv', mime='text/csv')

    with tabs[3]:
        st.subheader('Check credit readiness and published eligibility conditions')
        st.caption('Two independent checks: your credit-score indicator and publicly stated bank criteria. This is NOT an approval prediction. FINO does not store this profile in MySQL.')
        st.info('Results refresh automatically when you change a value. For unknown card-specific CIBIL cutoffs, the app will never assume a pass or rejection.')

        # Deliberately NOT a Streamlit form: changing any input immediately
        # reruns the calculation rather than displaying an old submitted result.
        with st.container(border=True):
            left, right = st.columns(2)
            with left:
                age = st.number_input('Age', min_value=18, max_value=100, value=25, key='elig_age_v22')
                income = st.number_input('Gross monthly income (₹)', min_value=0.0, value=45000.0,
                                         step=1000.0, key='elig_income_v22')
                employment = st.selectbox('Employment', ['Salaried', 'Self-employed', 'Student', 'Other'],
                                          key='elig_employment_v22')
            with right:
                credit_known = st.checkbox('I know my credit score', value=True, key='elig_known_v22')
                credit = st.number_input('CIBIL / credit score (300–900)', min_value=300, max_value=900,
                                         value=750, step=1, disabled=not credit_known, key='elig_score_v22')
                itr = st.number_input('Annual declared ITR income (self-employed only)', min_value=0.0,
                                      value=0.0, step=10000.0, disabled=employment != 'Self-employed',
                                      key='elig_itr_v22')
                citizen = st.checkbox('Indian citizen', value=True, key='elig_citizen_v22')

        submitted_score = credit if credit_known else None
        profile = credit_profile_assessment(submitted_score)
        outcomes = [(c, eligibility_details(c.id, age, income, employment, submitted_score,
                                            annual_itr=itr or None, indian_citizen=citizen)) for c in CARDS]
        no_mismatch = sum(not info['failed'] for _, info in outcomes)
        mismatched = sum(bool(info['failed']) for _, info in outcomes)

        st.markdown('#### 1. Credit-score assessment (general guidance)')
        if profile['score'] is None:
            responsive_metrics([('Credit score', 'Not entered'), ('Credit profile', 'Unknown')])
            st.info('Without a score, credit-history readiness cannot be assessed. Bank age/income criteria below can still be checked.')
        else:
            responsive_metrics([('Your credit score', str(profile['score'])),
                                ('General score indicator', profile['label'])])
            st.progress((profile['score'] - 300) / 600,
                        text=f"Score position: {profile['score']} on the 300–900 scale (NOT an approval probability)")
            if profile['level'] == 'strong':
                st.success('Your score is a strong general indicator. ' + profile['explanation'])
            elif profile['level'] == 'good':
                st.info('Your score is generally favourable. ' + profile['explanation'])
            elif profile['level'] == 'review':
                st.warning('Credit history deserves additional review. ' + profile['explanation'])
            else:
                st.warning('Potential credit-history concern. ' + profile['explanation'])
        st.caption('The score bands above are FINO educational guidance, not bank-specific minimum CIBIL scores. Changing 888 to 620 changes this assessment, but cannot override a bank’s published income/age requirements.')

        st.markdown('#### 2. Public bank criteria (independent of credit score)')
        responsive_metrics([
            ('Cards screened', len(outcomes)),
            ('No confirmed public-rule mismatch', no_mismatch),
            ('Published age / income / profile mismatch', mismatched),
        ])
        if profile['score'] is not None and profile['level'] in {'review', 'caution'}:
            st.warning('Credit-score advisory: every issuer will evaluate your credit history separately. FINO cannot determine which cards would reject this score, so the bank-criteria totals above are intentionally unchanged.')
        else:
            st.info('These bank-criteria totals can remain the same for different credit scores: they count only verified public requirements, not bank underwriting decisions.')

        failures = [(c, info['failed']) for c, info in outcomes if info['failed']]
        if failures:
            st.markdown('**Published rule mismatch reasons**')
            for card, reasons in failures:
                for reason in reasons:
                    st.write(f'• **{card.name}**: {reason}')

        st.markdown('#### 3. Card-by-card explanation')
        for card, info in outcomes:
            if profile['level'] == 'strong':
                score_note = 'Strong credit-score indicator (not bank approval)'
            elif profile['level'] == 'good':
                score_note = 'Generally good credit-score indicator'
            elif profile['level'] == 'review':
                score_note = 'Credit-history review advisable'
            elif profile['level'] == 'caution':
                score_note = 'Potential credit-score concern'
            else:
                score_note = 'Credit score not provided'
            with st.expander(f'{card.name} — {info["status"]} · {score_note}'):
                st.write(f'**Your general score assessment:** {score_note}.')
                st.caption('Issuer-specific credit-score thresholds are not verified, so this is NOT a card approval/rejection decision.')
                for item in info['passed']:
                    st.write(f'✅ {item}')
                for item in info['failed']:
                    st.write(f'❌ {item}')
                for item in info['unknown']:
                    st.write(f'❔ {item}')
                for item in info['notes']:
                    st.caption(item)
                st.link_button('Issuer source', info['source'])
                if card.id == 'hdfc_millennia':
                    st.link_button('Alternative HDFC FAQ', HDFC_ALT_SOURCE)
        st.warning('No confirmed published mismatch does not mean eligible/approved. Income, residency, documents, score history and internal issuer policies can still change the decision.')

    with tabs[4]:
        st.subheader('Real Indian card catalog')
        st.caption('Eight existing card products; reward rules are dated snapshots, not live issuer feeds. Product availability and fees must be rechecked.')
        banks=['All banks'] + sorted({c.bank for c in CARDS})
        bank_filter=st.selectbox('Filter by bank',banks)
        search=st.text_input('Search card or purpose',placeholder='e.g. Swiggy, groceries, bills, online')
        found=[c for c in CARDS if (bank_filter=='All banks' or c.bank==bank_filter) and
               (not search or search.lower() in (c.name+' '+c.notes+' '+CARD_INFO[c.id]['best_for']).lower())]
        st.metric('Listed cards',len(found))
        for card in found:
            d=CARD_INFO[card.id]
            with st.expander(f'{card.name} • {d["highlight"]}',expanded=False):
                st.write(f'**Bank:** {card.bank}')
                st.write(f'**Best for:** {d["best_for"]}')
                st.write(f'**Joining / annual fee:** {card.annual_fee}')
                st.write(f'**Annual fee waiver:** {d["waiver"]}')
                st.write(f'**Rewards:** {card.notes}')
                st.write(f'**Cashback caps:** {d["cap"]}')
                st.write(f'**Where rewards go:** {d["redemption"]}')
                st.write(f'**Common excluded transactions:** {d["exclusions"]}')
                st.caption('Card offers vary by MCC, merchant platform and statement date. Confirm issuer terms before financial decisions.')
                c1,c2=st.columns(2)
                with c1: st.link_button('Card & reward terms',card.url)
                with c2: st.link_button('Eligibility source',ELIGIBILITY_SOURCES[card.id])

    with tabs[5]:
        render_catalog_tab()
    with tabs[6]:
        render_changes_tab()



def budget_reminder_messages(limit, spent):
    """In-app reminders calculated only from the user's live MySQL figures."""
    if limit is None or spent is None:
        return [("info", "Connect local MySQL to display today's budget reminders.")]
    remaining = float(limit) - float(spent)
    if limit <= 0:
        return [("info", "Set your daily budget under Budget & Reminders to start tracking.")]
    used_percent = (float(spent) / float(limit)) * 100
    messages = []
    if remaining < 0:
        messages.append(("error", f"Budget exceeded by {rupees(-remaining)}. Review today's spending."))
    elif used_percent >= 80:
        messages.append(("warning", f"You've used {used_percent:.0f}% of today's budget. {rupees(remaining)} remains."))
    else:
        messages.append(("success", f"You're within budget. {rupees(remaining)} is still available today."))
    hour = indian_now().hour
    if hour < 12:
        messages.append(("info", "Morning tip: check your daily spending limit before making purchases."))
    elif hour < 17:
        messages.append(("info", "Afternoon check-in: stay on track with your remaining budget."))
    else:
        messages.append(("info", f"Evening summary so far: {rupees(spent)} spent today."))
    return messages


def splash_on_first_open():
    """Pure-CSS, non-blocking first-open splash (no JS or extra dependencies)."""
    if st.session_state.get("fino_splash_shown", False):
        return
    st.session_state["fino_splash_shown"] = True
    st.markdown(
        '<div class="fino-splash" role="status" aria-label="Welcome to FINO">'
        '<div class="fino-splash-inner">'
        '<div class="fino-splash-symbol">₹</div>'
        '<div class="fino-splash-name">'
        '<span>F</span><span>I</span><span>N</span><span>O</span>'
        '</div>'
        '<div class="fino-splash-subtitle">SMART PERSONAL FINANCE</div>'
        '<div class="fino-splash-loader"><span></span></div>'
        '</div></div>',
        unsafe_allow_html=True,
    )


@st.dialog("🌿 Welcome to FINO")
def welcome_dialog(daily_budget=None, spent=None):
    hello, emoji = greeting()
    st.markdown(f"### {emoji} {hello}!")
    st.write("Welcome back! Here's your money snapshot for today.")
    if daily_budget is not None and spent is not None:
        responsive_metrics([
            ("Daily budget", rupees(daily_budget)),
            ("Spent today", rupees(spent)),
            ("Remaining", rupees(daily_budget - spent)),
        ], dialog=True)
    st.markdown("#### 🔔 Your reminders")
    for level, message in budget_reminder_messages(daily_budget, spent):
        getattr(st, level)(message)
    st.caption("These are in-app reminders when FINO is open. Scheduled email/push delivery is not configured.")
    if st.button("Let's get started", type="primary", use_container_width=True, key="welcome_open_dashboard"):
        st.rerun()


@st.dialog("🔔 Budget reminders")
def reminders_dialog(daily_budget=None, spent=None):
    hello, emoji = greeting()
    st.markdown(f"### {emoji} {hello}!")
    if daily_budget is not None and spent is not None:
        responsive_metrics([
            ("Daily limit", rupees(daily_budget)),
            ("Spent", rupees(spent)),
            ("Left today", rupees(daily_budget - spent)),
        ], dialog=True)
    for level, message in budget_reminder_messages(daily_budget, spent):
        getattr(st, level)(message)
    st.caption("Live in-app status, not a scheduled background notification.")
    if st.button("Got it", type="primary", use_container_width=True, key="dismiss_reminder"):
        st.rerun()


def home_metrics():
    """Read live manual data; never use hard-coded demonstration values."""
    try:
        db.initialize()
        limit = db.get_budget()
        txns = db.list_transactions()
        today = indian_now().date()
        today_rows = txns[txns["transaction_date"].dt.date == today] if not txns.empty else txns
        today_spent = float(today_rows["transaction_amount"].sum()) if not txns.empty else 0.0
        return {"connected": True, "limit": limit, "spent": today_spent,
                "count": len(txns), "total": float(txns["transaction_amount"].sum()) if not txns.empty else 0.0,
                "transactions": txns}
    except Exception as exc:
        return {"connected": False, "error": str(exc), "limit": None, "spent": None,
                "count": None, "total": None, "transactions": pd.DataFrame()}


def render_home():
    hello, emoji = greeting()
    st.markdown(
        '<div class="fino-hero">'
        '<div class="fino-eyebrow">💳 FINO · Smart personal finance assistant</div>'
        f'<h1>{emoji} {escape(hello)}.<br><span class="fino-highlight">Take charge of your money.</span></h1>'
        '<p>One place to analyze bank statements, track daily expenses, manage your budget, '
        'and compare real Indian credit card rewards. Designed for a clear, simple local demo.</p>'
        '</div>', unsafe_allow_html=True
    )
    stats = home_metrics()
    if stats["connected"]:
        responsive_metrics([
            ("Daily budget", rupees(stats["limit"])),
            ("Spent today", rupees(stats["spent"])),
            ("Remaining today", rupees(stats["limit"] - stats["spent"])),
            ("Manual transactions", stats["count"]),
        ])
        if stats["limit"] > 0:
            st.progress(min(max(stats["spent"] / stats["limit"], 0), 1.0),
                        text=f"Daily budget used · {stats['spent']/stats['limit']:.0%}")
        if stats["spent"] > stats["limit"]:
            st.warning("Your daily spending limit has been exceeded.")
    else:
        st.info("Live budget cards will appear when your local MySQL server is connected. Statement analysis still works independently.")

    st.markdown('<div class="fino-section-head">Your FINO workspace</div>', unsafe_allow_html=True)
    tiles = [
        ("📄", "Bank Statement Analyzer", "Import CSV statements, review predicted categories, and visualize monthly spending.", "📄 Statement Analyzer"),
        ("💸", "Daily Expense Tracker", "Save Cash, UPI and card expenses in MySQL and analyze manual history separately.", "💸 Daily Expense Tracker"),
        ("🎯", "Budget & Reminders", "Manage a daily spending limit and monitor available balance as you spend.", "🎯 Budget & Reminders"),
        ("💳", "Credit Card Advisor", "Compare detailed rewards on 8 cards, browse the synced Indian card catalog, and check public eligibility criteria.", "💳 Credit Card Advisor"),
    ]
    for first in (0, 2):
        left, right = st.columns(2, gap="medium")
        for col, (ico, title, desc, nav_label) in zip((left, right), tiles[first:first+2]):
            with col:
                st.markdown(
                    f'<div class="fino-tile"><div class="fino-tile-icon">{ico}</div>'
                    f'<h3>{escape(title)}</h3><p>{escape(desc)}</p></div>',
                    unsafe_allow_html=True,
                )
                st.button(f"Open {title}", key=f"home_nav_{first}_{title}", use_container_width=True,
                          on_click=goto_page, args=(nav_label,))
    st.markdown('<div class="fino-section-head">What this prototype does</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="fino-strip">'
        '🧠 <b>ML:</b> original TF-IDF + Naive Bayes classifier with review options. '
        '📊 <b>Analytics:</b> statement and manual expense data stay separate. '
        '🔐 <b>Privacy:</b> statement uploads are not stored in MySQL. '
        '⚠️ <b>Scope:</b> local single-user app; no bank sync, guaranteed card approval, '
        'or scheduled external email messages.' '</div>', unsafe_allow_html=True,
    )
    # Show once per browser session, not on every Streamlit rerun or navigation.
    if not st.session_state.get("fino_welcome_shown", False):
        st.session_state["fino_welcome_shown"] = True
        welcome_dialog(stats["limit"], stats["spent"])


NAV_ITEMS = ["🏠 Home", "📄 Statement Analyzer", "💸 Daily Expense Tracker",
             "🎯 Budget & Reminders", "💳 Credit Card Advisor"]


def main():
    splash_on_first_open()
    st.sidebar.markdown(
        '<div class="fino-sidebar-logo"><div class="fino-sidebar-brand">'
        '<div class="fino-brand-icon">₹</div>'
        '<div><div class="fino-brand-wordmark">FINO</div>'
        '<div class="fino-brand-tagline">SMART PERSONAL FINANCE</div></div>'
        '</div></div>', unsafe_allow_html=True
    )
    st.sidebar.caption("WORKSPACE")
    choice = st.sidebar.radio("Navigation", NAV_ITEMS, key="fino_nav", label_visibility="collapsed")
    page = choice.split(" ", 1)[1]
    if st.sidebar.button("🔔 Open budget reminders", use_container_width=True, key="sidebar_budget_reminders"):
        stats = home_metrics()
        reminders_dialog(stats["limit"], stats["spent"])
    st.sidebar.markdown(
        '<div class="fino-sidebar-foot"><span class="fino-sidebar-pill">● LOCAL DEVELOPMENT</span>'
        '<div>MySQL · TF-IDF + Naive Bayes</div>'
        '<div>Statements and manual expenses stay separate.</div></div>', unsafe_allow_html=True
    )
    if page == "Home":
        render_home()
        add_footer()
        return
    try:
        model = model_loader()
    except Exception as exc:
        st.error(f"Original model cannot be loaded: {exc}")
        st.info("Models must be the trusted .pkl files provided by you, in models/ folder. See README.")
        return
    if page == "Statement Analyzer":
        render_statement(model)
        add_footer()
        return
    try:
        db.initialize()
    except Exception as exc:
        st.error(f"Local MySQL is not connected: {exc}")
        st.info("Install/start MySQL Server, create .env from .env.example, then refresh. No SQLite fallback is used.")
        return
    if page == "Daily Expense Tracker":
        render_manual(model)
    elif page == "Budget & Reminders":
        render_budget()
    else:
        render_cards()
    add_footer()


if __name__ == "__main__":
    main()
