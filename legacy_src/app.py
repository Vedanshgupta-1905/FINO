"""
Streamlit dashboard for the Credit Card Spend Categorization & Expense
Prediction system. Loads the models trained by train_model.py and lets the
user browse categorized spending, forecasts, and correct wrong categories.

Run:
    streamlit run src/app.py
"""
import json
import joblib
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

from train_model import clean_text  # reuse the same cleaning function used at training time

st.set_page_config(page_title="Credit Card Spend Dashboard", layout="wide")

MODELS_DIR = "models"
DATA_PATH = "data/processed/cleaned_transactions.csv"
CONFIDENCE_THRESHOLD = 0.55   # FR-2.3: below this, flag "Needs review"


# ---------- Cached loaders (so the app doesn't reload models on every click) ----------
@st.cache_resource
def load_models():
    tfidf = joblib.load(f"{MODELS_DIR}/tfidf_vectorizer.pkl")
    clf = joblib.load(f"{MODELS_DIR}/best_classifier.pkl")
    with open(f"{MODELS_DIR}/classifier_meta.json") as f:
        meta = json.load(f)
    le = None
    if meta.get("uses_label_encoder"):
        le = joblib.load(f"{MODELS_DIR}/label_encoder.pkl")
    return tfidf, clf, le, meta


@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH, parse_dates=["transaction_date"])
    return df


def classify_transaction(text, tfidf, clf, le):
    """FR-2.1 / FR-2.2 / FR-2.4: predict a category + confidence, or fall back
    to 'Uncategorized' if the text is empty or the model can't produce a usable result."""
    text = clean_text(text)
    if text == "":
        return "Uncategorized", 0.0
    try:
        X = tfidf.transform([text])
        proba = clf.predict_proba(X)[0]
        idx = np.argmax(proba)
        confidence = float(proba[idx])
        label = le.inverse_transform([idx])[0] if le is not None else clf.classes_[idx]
        return label, confidence
    except Exception:
        return "Uncategorized", 0.0


# ---------- Load everything ----------
tfidf, clf, le, meta = load_models()
df = load_data()

if "corrections" not in st.session_state:
    st.session_state.corrections = {}  # FR-2.5: in-memory overrides for this session

# ---------- Sidebar ----------
st.sidebar.header("Filters")
customer = st.sidebar.selectbox("Customer", sorted(df["customer_id"].unique()))
months_available = sorted(df[df["customer_id"] == customer]["month"].unique())
month = st.sidebar.selectbox("Month", months_available, index=len(months_available) - 1)

st.sidebar.markdown("---")
st.sidebar.caption(f"Active model: {meta['best_model']} (Macro F1 = {meta['macro_f1']})")

uploaded = st.sidebar.file_uploader("Upload a new transactions CSV (optional)", type="csv")
if uploaded is not None:
    required_cols = {"transaction_date", "merchant_name", "transaction_description", "transaction_amount"}
    new_df = pd.read_csv(uploaded)
    missing = required_cols - set(new_df.columns)
    if missing:
        st.sidebar.error(f"Missing required columns: {', '.join(missing)}")  # FR-1.2
    else:
        new_df["transaction_date"] = pd.to_datetime(new_df["transaction_date"])
        new_df = new_df[new_df["transaction_amount"] > 0]  # FR-1.3
        preds = new_df.apply(
            lambda r: classify_transaction(f"{r['merchant_name']} {r['transaction_description']}", tfidf, clf, le),
            axis=1, result_type="expand"
        )
        new_df["expense_category"], new_df["confidence"] = preds[0], preds[1]
        new_df["month"] = new_df["transaction_date"].dt.to_period("M").astype(str)
        df = pd.concat([df, new_df], ignore_index=True)
        st.sidebar.success(f"Added {len(new_df)} classified transactions.")

# ---------- Filtered data for the selected customer/month ----------
cust_df = df[df["customer_id"] == customer].copy()
month_df = cust_df[cust_df["month"] == month].copy()

# ---------- Top metric cards ----------
col1, col2, col3 = st.columns(3)
total_spend = month_df["transaction_amount"].sum()
top_category = (
    month_df.groupby("expense_category")["transaction_amount"].sum().idxmax()
    if not month_df.empty else "N/A"
)

monthly_totals = cust_df.groupby("month")["transaction_amount"].sum()
if len(monthly_totals) >= 1:
    forecast = monthly_totals.tail(3).mean()               # same trailing-average logic as train_model.py
    margin = monthly_totals.tail(3).std(ddof=0) if len(monthly_totals) > 1 else 0
else:
    forecast, margin = 0, 0

col1.metric("Total spend (selected month)", f"Rs {total_spend:,.0f}")
col2.metric("Forecast (next month, trailing avg)", f"Rs {forecast:,.0f}", f"+/- {margin:,.0f}")
col3.metric("Top category", top_category)

st.markdown("---")

# ---------- Monthly spend trend ----------
st.subheader("Monthly spend trend")
trend_df = monthly_totals.reset_index()
trend_df.columns = ["month", "amount"]
fig_line = px.line(trend_df, x="month", y="amount", markers=True)
st.plotly_chart(fig_line, use_container_width=True)

left, right = st.columns(2)

with left:
    st.subheader("Category breakdown (selected month)")
    if not month_df.empty:
        fig_pie = px.pie(month_df, names="expense_category", values="transaction_amount")
        st.plotly_chart(fig_pie, use_container_width=True)
    else:
        st.info("No transactions for this month.")

with right:
    st.subheader("Top merchants (selected month)")
    if not month_df.empty:
        top_merchants = (
            month_df.groupby("merchant_name")["transaction_amount"].sum()
            .sort_values(ascending=False).head(10).reset_index()
        )
        fig_bar = px.bar(top_merchants, x="transaction_amount", y="merchant_name", orientation="h")
        st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("No transactions for this month.")

st.markdown("---")

# ---------- Transaction table with manual correction (FR-2.5) ----------
st.subheader("Transactions (edit 'expense_category' to correct a prediction)")
display_cols = ["transaction_id", "transaction_date", "merchant_name",
                 "transaction_description", "transaction_amount", "expense_category"]
editable_df = month_df[display_cols].copy() if not month_df.empty else pd.DataFrame(columns=display_cols)

edited = st.data_editor(
    editable_df,
    column_config={
        "expense_category": st.column_config.SelectboxColumn(
            "expense_category",
            options=["Food", "Travel", "Shopping", "Bills", "Healthcare", "Education", "Entertainment", "Uncategorized"],
        )
    },
    disabled=["transaction_id", "transaction_date", "merchant_name", "transaction_description", "transaction_amount"],
    use_container_width=True,
    hide_index=True,
)

if not edited.equals(editable_df):
    for _, row in edited.iterrows():
        st.session_state.corrections[row["transaction_id"]] = row["expense_category"]
    st.success("Correction saved for this session. Wire this to your database's UPDATE statement for FR-2.5.")
