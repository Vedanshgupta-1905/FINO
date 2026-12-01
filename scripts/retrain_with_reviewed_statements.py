"""Optional local retraining using user-reviewed, CONSENTED, anonymized real merchant labels.

Usage:
    python scripts/retrain_with_reviewed_statements.py data/private/reviewed_labels.csv

File must have merchant_name,expense_category. Does not transmit data anywhere.
The old model is backed up before a new model replaces it.
"""
from pathlib import Path
import json
import re
import shutil
import sys
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import f1_score, accuracy_score, classification_report

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from fino.ml import CATEGORIES, clean_text


def retrain(csv_path):
    df=pd.read_csv(csv_path)
    need={'merchant_name','expense_category'}
    if not need.issubset(df.columns):
        raise ValueError('Input must include merchant_name and expense_category')
    df=df[['merchant_name','expense_category']].dropna().copy()
    df['merchant_name']=df.merchant_name.map(clean_text)
    df=df[(df.merchant_name.str.len()>2)&(df.expense_category.isin(CATEGORIES))]
    df=df.drop_duplicates().reset_index(drop=True)
    # Group by merchant prevents memorizing identical merchants across train and holdout.
    groups=df.groupby('expense_category')['merchant_name'].nunique()
    if not set(CATEGORIES).issubset(set(groups.index)) or groups.min()<5:
        raise ValueError('Need >=5 different correctly labelled merchants in EACH of the 7 categories for an evaluation. Collect more reviewed labels first.')
    merchant_groups=df.groupby('merchant_name',as_index=False).agg(expense_category=('expense_category','first'))
    train_merchants, test_merchants=train_test_split(merchant_groups, test_size=0.25,
                   random_state=42,stratify=merchant_groups['expense_category'])
    train=df[df.merchant_name.isin(set(train_merchants.merchant_name))]
    test=df[df.merchant_name.isin(set(test_merchants.merchant_name))]
    tfidf=TfidfVectorizer(ngram_range=(1,2),min_df=1,sublinear_tf=True)
    X_train=tfidf.fit_transform(train.merchant_name)
    X_test=tfidf.transform(test.merchant_name)
    clf=MultinomialNB(alpha=0.3)
    clf.fit(X_train, train.expense_category)
    predictions=clf.predict(X_test)
    f1=float(f1_score(test.expense_category,predictions,average='macro',zero_division=0))
    accuracy=float(accuracy_score(test.expense_category,predictions))
    print(classification_report(test.expense_category,predictions,zero_division=0))
    print('Held-out distinct-merchant Macro F1:',round(f1,3),'accuracy:',round(accuracy,3))
    print('Note: test sample is small and may not represent all banks; do not promise 100% accuracy.')
    proceed=input('Replace active classifier with this new model? Type YES: ').strip()
    if proceed!='YES':
        print('No files replaced.')
        return
    mdl=ROOT/'models'
    backup=ROOT/'models_original_backup'
    if not backup.exists():
        backup.mkdir()
        for name in ['best_classifier.pkl','tfidf_vectorizer.pkl','classifier_meta.json']:
            shutil.copy2(mdl/name, backup/name)
    # Train final model on all reviewed data AFTER heldout metrics have been recorded.
    tfidf_final=TfidfVectorizer(ngram_range=(1,2),min_df=1,sublinear_tf=True)
    X_all=tfidf_final.fit_transform(df.merchant_name)
    clf_final=MultinomialNB(alpha=0.3).fit(X_all,df.expense_category)
    joblib.dump(tfidf_final,mdl/'tfidf_vectorizer.pkl')
    joblib.dump(clf_final,mdl/'best_classifier.pkl')
    (mdl/'classifier_meta.json').write_text(json.dumps({'best_model':'Naive Bayes - reviewed real labels',
        'macro_f1':round(f1,4),'uses_label_encoder':False,
        'evaluation':'Held-out merchant groups, not all statements',
        'sample_count':len(df)},indent=2),encoding='utf-8')
    print('Model saved. Original model backed up in models_original_backup/. Restart Streamlit.')

if __name__=='__main__':
    if len(sys.argv)!=2:
        print('Usage: python scripts/retrain_with_reviewed_statements.py data/private/reviewed_labels.csv')
        sys.exit(2)
    retrain(Path(sys.argv[1]))
