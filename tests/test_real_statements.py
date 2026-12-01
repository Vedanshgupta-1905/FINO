from io import BytesIO
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from fino.statement import load_statement_table, normalize_statement, parse_amount, parse_date, merchant_from_narration
from fino.ml import ExpenseModel, CATEGORIES, label_by_rule
from fino.analytics import forecast_next_month_ml, monthly_totals

ROOT = Path(__file__).parents[1]


def parse_bank_sample(name):
    p=ROOT/'data'/name
    raw=load_statement_table(p.read_bytes(),p.name)
    return normalize_statement(raw)


def test_sample_has_debit_credit_split():
    df, report=parse_bank_sample('bank_debit_credit_example.csv')
    assert len(df)==3
    assert report['credits_ignored']==2
    assert df.transaction_amount.sum()==870


def test_preamble_detected():
    p=ROOT/'data'/'bank_debit_credit_example.csv'
    raw=load_statement_table(p.read_bytes(),p.name)
    assert 'Txn Date' in raw.columns
    assert 'Withdrawal Amt.' in raw.columns


def test_types_dr_cr():
    df, report=parse_bank_sample('bank_signed_amount_example.csv')
    assert len(df)==2
    assert df.transaction_amount.sum()==1950
    assert report['credits_ignored']==1


def test_signed_negatives():
    raw=pd.DataFrame({'Date':['01/11/2026','02/11/2026'],'Narration':['Debit at Uber','Salary'],'Amount':['-250','30000']})
    df, info=normalize_statement(raw)
    assert len(df)==1 and df.transaction_amount.iloc[0]==250
    assert info['direction_uncertain']


def test_explicit_positive_debit():
    raw=pd.DataFrame({'Date':['01/11/2026','02/11/2026'],'Description':['Amazon','Refund'],'Amount':[200,-100]})
    df, report=normalize_statement(raw,signed_mode='positive_debit')
    assert len(df)==1 and df.transaction_amount.iloc[0]==200


def test_cr_and_dr_suffix():
    raw=pd.DataFrame({'Date':['01/11/2026','02/11/2026'], 'Narration':['Purchase','Refund'],
                      'Amount':['350.00 Dr','90.00 Cr']})
    df,report=normalize_statement(raw)
    assert len(df)==1 and df.transaction_amount.iloc[0]==350


@pytest.mark.parametrize('value,expected',[('₹1,234.55',1234.55),('INR 900.00 DR',900),('(200.00)',-200),('--',None)])
def test_amount_parse(value,expected):
    assert parse_amount(value)==expected


def test_dates_parse():
    assert parse_date('15/11/2026').day==15
    assert parse_date('2026-11-15').day==15
    assert parse_date('11/15/2026', date_order='MDY').day==15


def test_user_defined_mapping():
    raw=pd.DataFrame({'Day':['03/11/2026'], 'Memo':['SWIGGY Order'], 'Money-Out':['260']})
    df,summary=normalize_statement(raw,mapping={'date':'Day','description':'Memo','debit':'Money-Out'})
    assert len(df)==1 and df.transaction_amount.iloc[0]==260


def test_excel_header_scanning(tmp_path):
    p=tmp_path/'test.xlsx'
    table=[['Account statement','','',''],['exported','','',''],['Date','Narration','Debit','Credit'],
           ['01/11/2026','Swiggy',350,None],['01/11/2026','Refund',None,10]]
    pd.DataFrame(table).to_excel(p,header=False,index=False)
    raw=load_statement_table(p.read_bytes(),p.name)
    df, info=normalize_statement(raw)
    assert len(df)==1 and df.transaction_amount.iloc[0]==350


def test_merchant_extraction():
    assert merchant_from_narration('UPI/DR/410239113/ZOMATO/ORDER')=='ZOMATO'


def test_original_uploaded_model_predicts():
    model=ExpenseModel()
    assert model.predict_detail('Zomato','online order')['expense_category']=='Food'
    assert model.predict_detail('Amazon','buying shoes')['expense_category']=='Shopping'


def test_unknown_merchant_review():
    r=ExpenseModel().predict_detail('UPI','UPI/DR/12394033/UnknownName')
    assert r['review_status']=='Needs review'


def test_model_prediction_is_separate_from_rule():
    detail=ExpenseModel().predict_detail('Zomato','Paid using UPI')
    assert 'Merchant rule' in detail['method']
    assert detail['ml_category'] in CATEGORIES


def test_statement_ml_on_three_expenses():
    df, info=parse_bank_sample('bank_debit_credit_example.csv')
    result=ExpenseModel().predict_frame(df)
    assert len(result)==3
    assert 'ml_category' in result
    assert 'review_status' in result


def test_forecast_is_unavailable_if_one_month():
    dates=['2026-10-01','2026-10-11']
    df=pd.DataFrame({'transaction_date':dates,'transaction_amount':[100,200]})
    assert forecast_next_month_ml(df) is None


def test_baseline_forecast_when_three_months():
    df=pd.DataFrame({'transaction_date':['2026-08-01','2026-09-01','2026-10-01'],
                     'transaction_amount':[100,200,300]})
    r=forecast_next_month_ml(df)
    assert r['month']=='2026-11'
    assert r['value']==200


def test_can_fit_rf_or_choose_baseline_with_twelve_months():
    months=pd.period_range('2025-01','2026-06',freq='M')
    amounts=[2000+i*50+(i%3)*120 for i in range(len(months))]
    df=pd.DataFrame({'transaction_date':[str(m)+'-10' for m in months], 'transaction_amount':amounts})
    result=forecast_next_month_ml(df)
    assert result['month']=='2026-07'
    assert result['method'].startswith(('3-month','Random Forest'))
    assert result['backtest_mae'] is not None
