"""Import Indian bank/credit-card statements without silently turning deposits into expenses.

Supports CSV, Excel (xlsx/xls with suitable engine), and best-effort text PDF tables.
Data only exists in memory; upload is NEVER automatically written to local MySQL.
"""
from __future__ import annotations

from io import BytesIO
import re
import unicodedata
import pandas as pd

DATE_NAMES = ['transaction date', 'txn date', 'transaction dt', 'date', 'tran date', 'txn dt', 'posting date', 'value date', 'date of transaction', 'transaction_date']
DESCRIPTION_NAMES = ['narration', 'description', 'transaction remarks', 'transaction details', 'particulars', 'details', 'remarks', 'merchant name', 'merchant', 'transaction description', 'transaction_description', 'payee', 'beneficiary']
DEBIT_NAMES = ['withdrawal amt', 'withdrawal amt.', 'withdrawal amount', 'debit amount', 'debit amt', 'debit', 'withdrawal', 'withdrawals', 'paid out', 'money out', 'dr amount', 'debit(rs)', 'debit (inr)']
CREDIT_NAMES = ['deposit amt', 'deposit amt.', 'deposit amount', 'credit amount', 'credit amt', 'credit', 'deposit', 'deposits', 'paid in', 'money in', 'cr amount']
AMOUNT_NAMES = ['amount', 'transaction amount', 'txn amount', 'transaction_amount', 'amount (inr)', 'amount (rs)', 'amount (in rs)', 'amount (in rs.)', 'amount in rs', 'amount in inr', 'amount (₹)']
TYPE_NAMES = ['dr cr', 'dr/cr', 'cr/dr', 'debit credit', 'debit/credit', 'transaction type', 'type', 'drcr', 'credit/debit', 'transaction_type']
IGNORE_DESCR = ['account number', 'customer id', 'statement period', 'opening balance', 'closing balance', 'generated on', 'ifsc code']


def normalize_header(value):
    text = unicodedata.normalize('NFKC', str(value)).lower().strip()
    return re.sub(r'[^a-z0-9]', '', text)


def _matching(columns, aliases):
    mapped = {normalize_header(name): name for name in columns}
    for name in aliases:
        if normalize_header(name) in mapped:
            return mapped[normalize_header(name)]
    return None


def auto_column_map(columns):
    cols = list(columns)
    return {
        'merchant': _matching(cols, ['merchant_name', 'merchant name', 'payee', 'beneficiary', 'merchant']),
        'date': _matching(cols, DATE_NAMES),
        'description': _matching(cols, DESCRIPTION_NAMES),
        'debit': _matching(cols, DEBIT_NAMES),
        'credit': _matching(cols, CREDIT_NAMES),
        'amount': _matching(cols, AMOUNT_NAMES),
        'type': _matching(cols, TYPE_NAMES),
    }


def _header_score(values):
    mapping = auto_column_map(values)
    return (3 if mapping['date'] is not None else 0) + (3 if mapping['description'] is not None else 0) + (3 if (mapping['debit'] is not None or mapping['amount'] is not None) else 0) + (1 if mapping['credit'] is not None else 0)


def _locate_header(table):
    """Handle bank CSV/XLSX preambles before the actual header row."""
    if table.empty:
        raise ValueError('The file has no rows.')
    best_index, best_score = 0, -1
    for i in range(min(len(table), 40)):
        score = _header_score(table.iloc[i].tolist())
        if score > best_score:
            best_index, best_score = i, score
    if best_score < 9:
        # No recognized row; still provide raw columns for manual mapping.
        table.columns = [f'Column {i+1}' for i in range(table.shape[1])]
        return table.dropna(how='all').reset_index(drop=True)
    columns = [str(x).strip() if not pd.isna(x) else f'Column {i+1}' for i, x in enumerate(table.iloc[best_index])]
    body = table.iloc[best_index+1:].copy().reset_index(drop=True)
    body.columns = columns
    return body.dropna(how='all').reset_index(drop=True)


def _read_csv_data(contents):
    failures = []
    import csv
    for encoding in ['utf-8-sig', 'utf-16', 'cp1252', 'latin1']:
        try:
            text=contents.decode(encoding)
        except UnicodeError:
            continue
        for delimiter in [',', '\t', ';', '|']:
            try:
                rows=list(csv.reader(text.splitlines(), delimiter=delimiter))
                if not rows: continue
                width=max(len(r) for r in rows[:150])
                if width < 2: continue
                rows=[r + ['']*(width-len(r)) if len(r)<=width else r[:width] for r in rows]
                raw=pd.DataFrame(rows).replace('', pd.NA)
                table=_locate_header(raw)
                if _header_score(table.columns) >= 9:
                    return table
            except Exception as exc:
                failures.append(str(exc))
    raise ValueError('Could not identify a bank transaction table in CSV. Try converting to Excel, or rename columns.')


def _read_excel_data(contents, ext):
    engine = 'openpyxl' if ext in {'.xlsx', '.xlsm'} else 'xlrd'
    book = pd.ExcelFile(BytesIO(contents), engine=engine)
    best = None
    for sheet in book.sheet_names:
        raw = pd.read_excel(book, sheet_name=sheet, header=None, dtype=str)
        if raw.empty:
            continue
        for i in range(min(len(raw), 40)):
            score = _header_score(raw.iloc[i].tolist())
            if best is None or score > best[0]:
                best = (score, raw)
    if best is None:
        raise ValueError('No transactions sheet found.')
    return _locate_header(best[1])


def _read_pdf_text_rows(pdf):
    """Fallback for text PDFs that draw rows without PDF ruling lines.

    Read date + description + amount + running balance on each line;
    infer debit/credit ONLY when the running balance reconciles. This
    prevents mistaking salary, refunds or incoming transfers for spending.
    No OCR and no guesswork for unknown statement layouts.
    """
    import math
    date_start = re.compile(r'^\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})\s+(.*)$')
    two_values = re.compile(r'^(.+?)\s+(?:₹\s*)?([\d,]+\.\d{2})\s+(?:₹\s*)?([\d,]+\.\d{2})\s*$')
    one_value = re.compile(r'^(.+?)\s+(?:₹\s*)?([\d,]+\.\d{2})\s*$')
    opening_value = re.compile(r'(?i)\bopening balance\s*[:：]?\s*₹?\s*([\d,]+\.\d{2})')
    rows = []
    previous_balance = None
    any_text = False
    for page in pdf.pages:
        # Plain text may be perfectly readable even if extract_tables() is empty.
        page_text = page.extract_text(x_tolerance=2, y_tolerance=3) or ''
        if page_text.strip():
            any_text = True
        for line in page_text.splitlines():
            match = date_start.match(line)
            if match:
                d, rest = match.groups()
                if re.search(r'(?i)^\s*(opening|closing)\s+balance\b', rest):
                    val = one_value.match(rest)
                    if val and 'opening' in rest.lower():
                        previous_balance = parse_amount(val.group(2))
                    continue
                values = two_values.match(rest)
                if not values:
                    continue
                desc, amount_text, balance_text = values.groups()
                amount = parse_amount(amount_text)
                balance = parse_amount(balance_text)
                if amount is None or balance is None or amount <= 0:
                    continue
                if previous_balance is None:
                    # If we do not know opening balance, do not guess debit/credit.
                    continue
                delta = round(balance - previous_balance, 2)
                previous_balance = balance
                if not math.isclose(abs(delta), amount, abs_tol=0.03):
                    # PDF might have interleaved/missed rows. Explicitly fail;
                    # a wrong financial report would be worse than an error.
                    raise ValueError(
                        'PDF amounts do not reconcile with running balances. '
                        'Please use the bank CSV/Excel export or the original sample CSV.'
                    )
                if delta == 0:
                    continue
                rows.append({'Date':d, 'Description':desc.strip(),
                             'Debit': f'{amount:.2f}' if delta < 0 else '',
                             'Credit': f'{amount:.2f}' if delta > 0 else '',
                             'Balance':f'{balance:.2f}'})
                continue
            # The opening balance may be listed in the statement header.
            opening = opening_value.search(line)
            if opening and previous_balance is None:
                previous_balance = parse_amount(opening.group(1))
    if rows:
        return pd.DataFrame(rows)
    if any_text:
        raise ValueError('This PDF has readable text but no recognized, reconcilable transaction rows. '
                         'Try its CSV version or export CSV/Excel from your bank.')
    raise ValueError('This PDF has no selectable text; image/scanned PDFs need OCR or a bank CSV/Excel export.')

def _read_pdf_data(contents, password=None):
    import pdfplumber
    try:
        with pdfplumber.open(BytesIO(contents), password=password or None) as pdf:
            frames = []
            for page in pdf.pages:
                for table in page.extract_tables() or []:
                    if not table or len(table) < 2:
                        continue
                    raw = pd.DataFrame(table)
                    # Some pages have table headers; others are continuation-only.
                    parsed = _locate_header(raw)
                    if _header_score(parsed.columns) >= 9:
                        frames.append(parsed)
            if frames:
                return pd.concat(frames, ignore_index=True)
            return _read_pdf_text_rows(pdf)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f'PDF could not be read (perhaps password-protected or scanned): {str(exc)[:140]}') from exc


def load_statement_table(contents, filename, password=None):
    ext = '.' + filename.lower().rsplit('.', 1)[-1]
    if ext in {'.csv', '.txt', '.tsv'}:
        return _read_csv_data(contents)
    if ext in {'.xlsx', '.xlsm', '.xls'}:
        return _read_excel_data(contents, ext)
    if ext == '.pdf':
        return _read_pdf_data(contents, password=password)
    raise ValueError('Supported file types: CSV, XLSX, XLS, text PDF.')


def parse_amount(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text in {'', '-', '--', 'nan', 'None'}:
        return None
    # INR 1,234.00, ₹1,234, (1,234.00), 1,234 DR/CR
    parens = text.startswith('(') and text.endswith(')')
    text = re.sub(r'(?i)\b(?:INR|RS|DR|CR)\b', '', text)
    text = re.sub(r'(?i)(?:cr|dr)$', '', text)
    text = text.replace('₹','').replace(',', '').replace(' ', '').replace('(', '').replace(')', '')
    try:
        number = float(text)
        return -number if parens else number
    except ValueError:
        return None


def parse_date(value, date_order='DMY'):
    if value is None or pd.isna(value):
        return pd.NaT
    if isinstance(value, (int, float)):
        # Excel serial dates: safeguard large number ranges
        if 20000 <= float(value) <= 90000:
            return pd.to_datetime(value, unit='D', origin='1899-12-30', errors='coerce')
    text = str(value).strip()
    if not text or text.lower() in {'nan','none','date'}:
        return pd.NaT
    if re.match(r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}', text):
        return pd.to_datetime(text, errors='coerce', yearfirst=True)
    if re.fullmatch(r'\d{5}(?:\.0)?', text):
        return pd.to_datetime(float(text), unit='D', origin='1899-12-30', errors='coerce')
    return pd.to_datetime(text, errors='coerce', dayfirst=date_order != 'MDY')


def _direction(value, raw=None):
    text = str(value if value is not None else '').lower().strip()
    if re.search(r'\b(?:cr|credit|deposit|refund)\b', text):
        return 'credit'
    if re.search(r'\b(?:dr|debit|withdrawal|purchase)\b', text):
        return 'debit'
    if raw is not None:
        suffix = str(raw).strip().lower()
        if re.search(r'(?i)\bcr\b\s*$', suffix):
            return 'credit'
        if re.search(r'(?i)\bdr\b\s*$', suffix):
            return 'debit'
    return ''


def merchant_from_narration(narration):
    """Conservatively extract merchant from UPI/NEFT/card text; keep original narration intact."""
    text = str(narration or '').strip()
    if not text:
        return 'Unknown merchant'
    # Clear merchant names (preserve for rule classification); do not pull account identifiers as merchant.
    parts = [x.strip(' -_') for x in re.split(r'[/|;]+', text) if x and x.strip(' -_')]
    skip = re.compile(r'(?i)^(upi|imps|neft|rtgs|txn|payment|debit|credit|dr|cr|p2m|p2p|ref|trf|pos|ecom|at m|atm|to|from|transfer|by|int|inb|mob)$')
    for part in parts:
        if any(k in part.lower() for k in ['@ybl', '@ok', '@paytm', '@upi', '@ibl', '@axl']):
            part = part.split('@')[0]
        if (not skip.fullmatch(part) and not re.fullmatch(r'\d{5,}', part) and not re.fullmatch(r'[A-Za-z0-9]{12,}',part)
            and not re.fullmatch(r'[xX*]+\d{2,}', part) and re.search('[a-zA-Z]', part)):
            return part[:110]
    return text[:110]


def normalize_statement(raw, mapping=None, date_order='DMY', signed_mode='auto'):
    """Return (expenses_df, summary) using only outgoing/debit transactions.

    signed_mode: auto|negative_debit|positive_debit. Unknown direction in auto is
    explicitly disclosed in summary; user must verify it before analysis.
    """
    if raw.empty:
        raise ValueError('The statement contains no transactions.')
    columns = auto_column_map(raw.columns)
    columns.update({k:v for k,v in (mapping or {}).items() if v is not None and v != '(None)'})
    dtcol, dscol = columns['date'], columns['description']
    merchantcol = columns.get('merchant')
    if not dtcol or not dscol or (not columns['debit'] and not columns['amount']):
        raise ValueError('Map the Date, Description and Debit or Amount columns before analysing.')
    date_series = raw[dtcol].map(lambda x: parse_date(x, date_order))
    descriptions = raw[dscol].fillna('').astype(str).str.strip()
    amountcol, debitcol, creditcol, typecol = (columns.get(k) for k in ('amount','debit','credit','type'))
    amt = raw[amountcol].map(parse_amount) if amountcol else pd.Series([None]*len(raw), index=raw.index, dtype='float64')
    debit = raw[debitcol].map(parse_amount) if debitcol else pd.Series([None]*len(raw), index=raw.index, dtype='float64')
    credit = raw[creditcol].map(parse_amount) if creditcol else pd.Series([None]*len(raw), index=raw.index, dtype='float64')
    types = raw[typecol] if typecol else pd.Series(['']*len(raw), index=raw.index)
    selected = []
    unclear = False
    credit_count = invalid_count = 0
    for i in raw.index:
        if pd.isna(date_series.loc[i]):
            invalid_count += 1
            continue
        t = _direction(types.loc[i], raw[amountcol].loc[i] if amountcol else None)
        if debitcol:
            a = debit.loc[i]
            if a is None or pd.isna(a) or a == 0:
                credit_count += 1
                continue
            if creditcol and not pd.isna(credit.loc[i]) and credit.loc[i] != 0:
                invalid_count += 1
                continue
            out = abs(float(a))
        else:
            a = amt.loc[i]
            if a is None or pd.isna(a) or a == 0:
                invalid_count += 1
                continue
            a = float(a)
            if t == 'credit':
                credit_count += 1
                continue
            if t == 'debit':
                out = abs(a)
            elif signed_mode == 'negative_debit':
                if a >= 0:
                    credit_count += 1
                    continue
                out = -a
            elif signed_mode == 'positive_debit':
                if a <= 0:
                    credit_count += 1
                    continue
                out = a
            elif (amt.dropna() < 0).any() and (amt.dropna() > 0).any():
                # Default bank convention: negatives are withdrawals. Verify with user.
                if a > 0:
                    credit_count += 1
                    continue
                out = -a
                unclear = True
            else:
                out = abs(a)
                unclear = True
        if not descriptions.loc[i] or descriptions.loc[i].lower() in {'nan','none'}:
            invalid_count += 1
            continue
        raw_description = descriptions.loc[i]
        direct_merchant = str(raw[merchantcol].loc[i]).strip() if merchantcol and not pd.isna(raw[merchantcol].loc[i]) else ''
        selected.append({'transaction_date': date_series.loc[i],
                         'merchant_name': direct_merchant or merchant_from_narration(raw_description),
                         'transaction_description': raw_description,
                         'transaction_amount': round(out, 2),
                         'original_row': int(i)+1})
    expenses = pd.DataFrame(selected)
    if expenses.empty:
        raise ValueError('No valid outgoing/debit transactions found. Check mapping and debit/credit direction.')
    expenses = expenses.reset_index(drop=True)
    expenses.insert(0, 'transaction_id', [f'ST-{x+1:05d}' for x in range(len(expenses))])
    expenses['month'] = expenses['transaction_date'].dt.to_period('M').astype(str)
    summary = {'rows_read': len(raw), 'expenses': len(expenses), 'credits_ignored': credit_count,
               'invalid_ignored': invalid_count, 'direction_uncertain': unclear,
               'mapping': columns}
    return expenses, summary


def read_statement(file_or_bytes, filename='transactions.csv', mapping=None, date_order='DMY', signed_mode='auto', password=None):
    contents = file_or_bytes if isinstance(file_or_bytes, bytes) else file_or_bytes.read()
    raw = load_statement_table(contents, filename, password=password)
    return normalize_statement(raw, mapping=mapping, date_order=date_order, signed_mode=signed_mode)
