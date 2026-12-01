"""
Full offline training pipeline:
  1. Load + clean raw transactions
  2. Build TF-IDF text features + numeric features
  3. Train & compare Naive Bayes / Logistic Regression / Random Forest / XGBoost
  4. Save the best classifier + vectorizer to models/
  5. Aggregate monthly spend and fit a simple forecasting baseline
  6. Save the forecaster to models/

Run:
    python src/train_model.py
"""
import re
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, precision_score, recall_score, accuracy_score

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False
    print("xgboost not installed — skipping it (pip install xgboost to include it).")

RAW_PATH = "data/raw/sample_transactions.csv"
PROCESSED_PATH = "data/processed/cleaned_transactions.csv"
MODELS_DIR = "models"


def clean_text(s):
    if pd.isna(s) or s == "":
        return ""
    s = str(s).lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_and_clean(path):
    df = pd.read_csv(path)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["merchant_clean"] = df["merchant_name"].apply(clean_text)
    df["description_clean"] = df["transaction_description"].apply(clean_text)
    # combine merchant + description into one text field for TF-IDF (FR-2.1 empty-text case handled in app.py)
    df["text_for_tfidf"] = (df["merchant_clean"] + " " + df["description_clean"]).str.strip()
    df["day_of_week"] = df["transaction_date"].dt.dayofweek
    df["month"] = df["transaction_date"].dt.to_period("M").astype(str)
    df = df[df["transaction_amount"] > 0].copy()   # FR-1.3: drop non-positive amounts
    return df


def train_classifiers(df):
    tfidf = TfidfVectorizer(max_features=500, stop_words="english")
    X_text = tfidf.fit_transform(df["text_for_tfidf"])
    y = df["expense_category"]

    X_train, X_test, y_train, y_test = train_test_split(
        X_text, y, test_size=0.2, random_state=42, stratify=y
    )

    candidates = {
        "Naive Bayes": MultinomialNB(),
        "Logistic Regression": LogisticRegression(max_iter=1000),
        "Random Forest": RandomForestClassifier(n_estimators=150, n_jobs=-1, random_state=42),
    }
    if HAS_XGB:
        # XGBoost needs integer-encoded labels
        from sklearn.preprocessing import LabelEncoder
        le = LabelEncoder()
        y_train_enc = le.fit_transform(y_train)
        y_test_enc = le.transform(y_test)
        candidates["XGBoost"] = (XGBClassifier(n_jobs=-1, tree_method="hist", eval_metric="mlogloss"), le)

    results = []
    best_name, best_model, best_f1, best_extra = None, None, -1, None

    for name, model in candidates.items():
        extra = None
        if isinstance(model, tuple):
            model, extra = model  # XGBoost + label encoder
            model.fit(X_train, extra.transform(y_train))
            preds_enc = model.predict(X_test)
            preds = extra.inverse_transform(preds_enc)
        else:
            model.fit(X_train, y_train)
            preds = model.predict(X_test)

        macro_f1 = f1_score(y_test, preds, average="macro", zero_division=0)
        acc = accuracy_score(y_test, preds)
        precision = precision_score(y_test, preds, average="macro", zero_division=0)
        recall = recall_score(y_test, preds, average="macro", zero_division=0)
        results.append({"model": name, "accuracy": round(acc, 3), "macro_precision": round(precision, 3),
                         "macro_recall": round(recall, 3), "macro_f1": round(macro_f1, 3)})

        if macro_f1 > best_f1:
            best_name, best_model, best_f1, best_extra = name, model, macro_f1, extra

    results_df = pd.DataFrame(results).sort_values("macro_f1", ascending=False)
    print("\nModel comparison (Section 3 / Section 5 of your build guide):")
    print(results_df.to_string(index=False))

    joblib.dump(tfidf, f"{MODELS_DIR}/tfidf_vectorizer.pkl")
    joblib.dump(best_model, f"{MODELS_DIR}/best_classifier.pkl")
    if best_extra is not None:
        joblib.dump(best_extra, f"{MODELS_DIR}/label_encoder.pkl")
    with open(f"{MODELS_DIR}/classifier_meta.json", "w") as f:
        json.dump({"best_model": best_name, "macro_f1": round(best_f1, 3),
                   "uses_label_encoder": best_extra is not None}, f, indent=2)

    print(f"\nBest model: {best_name} (Macro F1 = {best_f1:.3f}) -> saved to {MODELS_DIR}/best_classifier.pkl")
    return results_df


def train_forecaster(df):
    monthly = df.groupby(["customer_id", "month"])["transaction_amount"].sum().reset_index()
    monthly = monthly.sort_values(["customer_id", "month"])
    # Level-0 baseline: trailing 3-month rolling average (matches FR-3.5 fallback)
    monthly["forecast"] = monthly.groupby("customer_id")["transaction_amount"].transform(
        lambda x: x.rolling(3, min_periods=1).mean().shift(1)
    )
    evaluable = monthly.dropna(subset=["forecast"])
    mae = float(np.mean(np.abs(evaluable["transaction_amount"] - evaluable["forecast"])))
    print(f"\nForecast baseline (trailing 3-month average) MAE: {mae:.2f}")

    monthly.to_csv(f"{MODELS_DIR}/monthly_aggregates.csv", index=False)
    with open(f"{MODELS_DIR}/forecaster_meta.json", "w") as f:
        json.dump({"method": "trailing_3_month_average", "mae": round(mae, 2)}, f, indent=2)
    return monthly


if __name__ == "__main__":
    df = load_and_clean(RAW_PATH)
    df.to_csv(PROCESSED_PATH, index=False)
    print(f"Cleaned {len(df)} rows -> {PROCESSED_PATH}")

    train_classifiers(df)
    train_forecaster(df)
    print("\nDone. Now run: streamlit run src/app.py")
