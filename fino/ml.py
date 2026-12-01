"""Original saved TF-IDF/Naive Bayes model with conservative narration rules.

The uploaded model trained on *synthetic* examples; rule hits are labelled as rules,
not as ML predictions. Unrecognized narration is flagged for human review.
"""
import json
import re
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / 'models'
CATEGORIES = ['Food', 'Travel', 'Shopping', 'Bills', 'Healthcare', 'Education', 'Entertainment']

STRONG_RULES = {
    'Food': [r'\bzomato\b', r'\bswiggy\b', r'\bdominos?\b', r'\bblinkit\b', r'\bzepto\b', r'\brestaurant\b',r'\bcafe\b',r'\bbigbasket\b'],
    'Travel': [r'\buber\b',r'\bola\b',r'\birctc\b',r'\bindigo\b',r'\bmakemytrip\b',r'\brapido\b',r'\bpetrol\b',r'\bpump\b'],
    'Shopping': [r'\bamazon\b',r'\bflipkart\b',r'\bmyntra\b',r'\bajio\b',r'\bmeesho\b',r'\bnykaa\b',r'\bdecathlon\b'],
    'Bills': [r'\belectricity\b',r'\bairtel\b',r'\bjio\b',r'\bbroadband\b',r'\brecharge\b',r'\bwater bill\b',r'\bgas bill\b'],
    'Healthcare': [r'\bpharmacy\b',r'\bapollo\b',r'\bpracto\b',r'\bhospital\b',r'\b1mg\b',r'\bmedplus\b'],
    'Education': [r'\bcoursera\b',r'\budemy\b',r'\btuition\b',r'\bcollege fee\b',r'\bschool fee\b'],
    'Entertainment': [r'\bnetflix\b',r'\bspotify\b',r'\bbookmyshow\b',r'\bpvr\b',r'\bhotstar\b'],
}
TRANSFER_PATTERNS = [r'\bself transfer\b',r'\bown account\b',r'\btransfer to self\b',r'\bloan disbursement\b',r'\bmutual fund\b']

def clean_text(value):
    if value is None or pd.isna(value): return ''
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9\s]', ' ', str(value).lower())).strip()


def label_by_rule(merchant, narration):
    text = clean_text(str(merchant or '') + ' ' + str(narration or ''))
    for pattern in TRANSFER_PATTERNS:
        if re.search(pattern, text):
            return 'Uncategorized', 'Transfer/investment; check if this is an expense'
    hits = [label for label, patterns in STRONG_RULES.items() if any(re.search(p,text) for p in patterns)]
    if len(hits) == 1:
        return hits[0], 'Recognized merchant keyword'
    return None, ''

class ExpenseModel:
    def __init__(self):
        # joblib/pickle may execute code, so use only the trusted uploaded model artifacts.
        self.tfidf=joblib.load(MODEL_DIR/'tfidf_vectorizer.pkl')
        self.model=joblib.load(MODEL_DIR/'best_classifier.pkl')
        self.meta=json.loads((MODEL_DIR/'classifier_meta.json').read_text(encoding='utf-8'))
        self.encoder=joblib.load(MODEL_DIR/'label_encoder.pkl') if self.meta.get('uses_label_encoder') else None

    def predict_detail(self, merchant, description=''):
        text=clean_text(f'{merchant or ""} {description or ""}')
        if not text:
            return {'expense_category':'Uncategorized','ml_category':'Uncategorized','ml_confidence':0.0,
                    'confidence':0.0,'method':'Empty text','review_status':'Needs review'}
        rule, explanation=label_by_rule(merchant, description)
        vector=self.tfidf.transform([text])
        if vector.nnz == 0:
            ml_label,ml_conf='Uncategorized',0.0
        else:
            prob=self.model.predict_proba(vector)[0]
            idx=int(np.argmax(prob))
            ml_label=str(self.encoder.inverse_transform([idx])[0] if self.encoder is not None else self.model.classes_[idx])
            ml_conf=float(prob[idx])
        if rule is not None:
            return {'expense_category':rule,'ml_category':ml_label,'ml_confidence':ml_conf,
                    'confidence':None,'method':f'Merchant rule: {explanation}',
                    'review_status':'Needs review' if rule=='Uncategorized' else 'Rule match — verify'}
        return {'expense_category':ml_label,'ml_category':ml_label,'ml_confidence':ml_conf,
                'confidence':ml_conf,'method':'Original TF-IDF + Naive Bayes',
                'review_status':'Needs review' if ml_conf < 0.70 or vector.nnz < 2 else 'ML prediction — verify'}

    def predict(self, merchant, description=''):
        r=self.predict_detail(merchant,description)
        return r['expense_category'],r['ml_confidence'], ('Needs review' if 'review' in r['review_status'].lower() else '')

    def predict_frame(self,df):
        result=df.copy()
        details=[self.predict_detail(m,d) for m,d in zip(result['merchant_name'].fillna(''), result['transaction_description'].fillna(''))]
        for key in ['expense_category','ml_category','ml_confidence','confidence','method','review_status']:
            result[key]=[d[key] for d in details]
        return result


def redact_training_export(classified):
    """Create user-reviewed training examples without raw statement/account references."""
    clean=classified[['merchant_name','expense_category']].copy()
    clean['merchant_name']=clean['merchant_name'].astype(str).str.replace(r'\d{4,}', '[ID]',regex=True)
    clean['merchant_name']=clean['merchant_name'].str.replace(r'\b\S+@\S+\b','[VPA]',regex=True)
    clean=clean[clean['expense_category'].isin(CATEGORIES)]
    return clean
