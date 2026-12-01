from pathlib import Path
from io import BytesIO
import pandas as pd
from fino.statement import load_statement_table,normalize_statement

ROOT=Path(__file__).parents[1]

def test_public_specimen_csv():
    p=ROOT/'data'/'sample_specimen_bank_32_transactions.csv'
    raw=load_statement_table(p.read_bytes(),p.name)
    expenses, info=normalize_statement(raw)
    assert len(raw)==32
    assert len(expenses)==28
    assert info['credits_ignored']==4
    assert abs(expenses.transaction_amount.sum()-69405.65)<0.01

def test_pdf_extract_text_without_table_grid():
    # Simulates an actual text-layer PDF where pdfplumber.extract_tables() returns [].
    from reportlab.pdfgen import canvas
    output=BytesIO()
    c=canvas.Canvas(output)
    c.drawString(80,760,'Opening balance 48,230.55')
    for y,text in [(730,'01/08/2026 Opening balance 48,230.55'),
                   (710,'01/08/2026 Salary - Example Traders (fictional) 62,500.00 110,730.55'),
                   (690,'01/08/2026 Rent - standing order 18,500.00 92,230.55'),
                   (670,'02/08/2026 UPI - Corner Cafe 245.00 91,985.55'),
                   (650,'02/08/2026 Closing balance 91,985.55')]:
        c.drawString(80,y,text)
    c.showPage();c.save()
    raw=load_statement_table(output.getvalue(),'test.pdf')
    expenses,info=normalize_statement(raw)
    assert len(raw)==3 and len(expenses)==2
    assert info['credits_ignored']==1
    assert abs(expenses.transaction_amount.sum()-18745)<0.001

def test_no_guess_for_unreconciled_pdf():
    from reportlab.pdfgen import canvas
    output=BytesIO()
    c=canvas.Canvas(output)
    c.drawString(80,760,'Opening balance 1,000.00')
    c.drawString(80,730,'01/08/2026 Food 200.00 650.00')
    c.showPage();c.save()
    import pytest
    with pytest.raises(ValueError,match='reconcile'):
        load_statement_table(output.getvalue(),'test.pdf')
