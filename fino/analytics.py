"""Independent analytics. Forecast from observed monthly history only."""
import numpy as np
import pandas as pd


def monthly_totals(df, date_col='transaction_date', amount_col='transaction_amount'):
    if df.empty:
        return pd.DataFrame(columns=['month','amount'])
    w=df.copy()
    w[date_col]=pd.to_datetime(w[date_col],errors='coerce')
    w[amount_col]=pd.to_numeric(w[amount_col],errors='coerce')
    w=w.dropna(subset=[date_col,amount_col])
    if w.empty: return pd.DataFrame(columns=['month','amount'])
    w['month']=w[date_col].dt.to_period('M').astype(str)
    return w.groupby('month',as_index=False)[amount_col].sum().rename(columns={amount_col:'amount'}).sort_values('month')


def _history(df,date_col='transaction_date',amount_col='transaction_amount'):
    summary=monthly_totals(df,date_col,amount_col)
    if summary.empty: return np.array([]),None
    periods=pd.period_range(summary['month'].iloc[0],summary['month'].iloc[-1],freq='M')
    indexed=summary.set_index('month')['amount']
    return np.array([float(indexed.get(str(p),0.0)) for p in periods]), periods[-1]


def forecast_next_month(df, date_col='transaction_date', amount_col='transaction_amount'):
    vals,last=_history(df,date_col,amount_col)
    if len(vals)<3: return None
    forecast=float(np.mean(vals[-3:]))
    return {'month':str(last+1),'value':round(max(0,forecast),2), 'method':'3-month moving average baseline',
            'history_months':len(vals),'backtest_mae':None, 'baseline_mae':None}


def forecast_next_month_ml(df, date_col='transaction_date', amount_col='transaction_amount'):
    """Fit/evaluate RandomForest on >=12 consecutive calendar months, walk-forward vs baseline.

    This is a per-upload experimental model and is NOT a trained bank-wide model.
    """
    values,last=_history(df,date_col,amount_col)
    baseline=forecast_next_month(df,date_col,amount_col)
    if len(values)<12 or baseline is None:
        return baseline
    from sklearn.ensemble import RandomForestRegressor
    # We need at least 9 training rows plus 3 chronological validation rows.
    X=[];y=[]
    for i in range(3,len(values)):
        X.append([values[i-1],values[i-2],values[i-3],np.mean(values[i-3:i])])
        y.append(values[i])
    X=np.array(X);y=np.array(y)
    if len(X)<9:
        return baseline
    # Fit exclusively on earlier months; evaluate final 3 months without train/validation leakage.
    cutoff=len(X)-3
    model=RandomForestRegressor(n_estimators=120,max_depth=5,min_samples_leaf=2,random_state=42)
    model.fit(X[:cutoff],y[:cutoff])
    holdout=model.predict(X[cutoff:])
    model_mae=float(np.mean(np.abs(holdout-y[cutoff:])))
    baseline_preds=X[cutoff:,3]
    baseline_mae=float(np.mean(np.abs(baseline_preds-y[cutoff:])))
    if model_mae >= baseline_mae:
        baseline.update({'backtest_mae':round(model_mae,2),'baseline_mae':round(baseline_mae,2),
                         'method':'3-month average (outperformed local ML on holdout)'})
        return baseline
    model.fit(X,y)
    next_features=np.array([[values[-1],values[-2],values[-3],np.mean(values[-3:])]])
    return {'month':str(last+1),'value':round(max(0,float(model.predict(next_features)[0])),2),
            'method':'Random Forest regression (trained on this statement history)',
            'history_months':len(values), 'backtest_mae':round(model_mae,2),'baseline_mae':round(baseline_mae,2)}
