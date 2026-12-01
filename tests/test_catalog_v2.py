"""New v2 tests run without live internet or MySQL; use only public sample-like rows."""
from __future__ import annotations
from decimal import Decimal
import pytest
from fino.card_catalog_v2 import (
    CatalogError,parse_cards,parse_changes,download_public_catalog,
    import_csv_pair,_fetch_csv, CATALOG_CSV_URL, CHANGES_CSV_URL,
)

CARDS_CSV = b'''id,card_name,issuer,status,annual_fee,joining_fee,base_return_pct,annual_fee_status,source_quality,date_read,source_product_page,url,reward_caps
101,Card Alpha,Example Issuer,open,499,199,1.5,issuer,primary,2026-11-20,https://example.org/alpha,https://m16s.in/cards/card-alpha,\n102,Card Beta,Example Issuer,invite-only,,,0.5,not found,mixed,2026-11-20,https://example.org/beta,https://m16s.in/cards/card-beta,Monthly cap varies
'''
CHANGES_CSV = b'''change_id,card_id,card_name,bank,change_type,area,effective,title,summary,source_url
change-123,101,Card Alpha,Example Issuer,cut,rewards,2027-01-01,Reward revision,Issuer announces lower reward rate,https://example.org/notice
'''


def test_two_cards_with_missing_fees():
    out=parse_cards(CARDS_CSV)
    assert len(out)==2
    assert out[0]['annual_fee']==Decimal('499')
    assert out[1]['annual_fee'] is None  # unknown != no annual fee
    assert out[0]['source_quality']=='primary'
    assert '"annual_fee": "issuer"' in out[0]['field_status_json']
    assert out[1]['availability']=='invite-only'


def test_duplicate_card_ids_are_rejected():
    with pytest.raises(CatalogError, match='Duplicate'):
        parse_cards(CARDS_CSV+CARDS_CSV.split(b'\n')[1]+b'\n')


def test_bad_card_headers_are_rejected():
    with pytest.raises(CatalogError,match='columns'):
        parse_cards('card,bank\nfoo,bar')


def test_empty_cards_rejected():
    with pytest.raises(CatalogError):
        parse_cards('id,issuer,card_name\n')


def test_changes_with_issuer_source():
    changes=parse_changes(CHANGES_CSV)
    assert len(changes)==1
    assert changes[0]['effective']=='2027-01-01'
    assert changes[0]['card_key']=='m16s:101'
    assert changes[0]['source_url']=='https://example.org/notice'


def test_malformed_csv_rejected():
    with pytest.raises(CatalogError):
        parse_cards(b'id,card_name,issuer\n1,One,Bank,extra\n')


def test_size_limit_and_disallowed_url():
    with pytest.raises(CatalogError):
        parse_cards(b'x'*(9_000_001))
    with pytest.raises(CatalogError):
        _fetch_csv('https://not-approved.example/cards.csv')


def test_only_allowed_download_urls():
    calls=[]
    class Response:
        def __init__(self,content): self.content=content
        def raise_for_status(self): pass
    def getter(url,**kwargs):
        calls.append(url)
        return Response(CARDS_CSV if url==CATALOG_CSV_URL else CHANGES_CSV)
    a,b=download_public_catalog(get=getter)
    assert a==CARDS_CSV and b==CHANGES_CSV
    assert calls==[CATALOG_CSV_URL, CHANGES_CSV_URL]


class FakeCursor:
    def __init__(self,conn):
        self.conn=conn
        self.last=None
    def execute(self,query,params=()):
        self.last=(query,params)
        if 'INSERT INTO card_catalog_v2' in query:
            self.conn.card_writes+=1
            assert len(params)==28
            assert query.count('%s')==28
        if 'INSERT INTO card_changes_v2' in query:
            self.conn.change_writes+=1
            assert len(params)==14
    def fetchall(self):
        if 'SELECT card_key, record_hash' in self.last[0]:
            return list(self.conn.existing.items())
        return []
    def close(self): pass

class FakeConn:
    def __init__(self,existing=None):
        self.existing=existing or {}
        self.card_writes=0
        self.change_writes=0
        self.commits=0
        self.closed=False
        self.rolled_back=False
    def cursor(self): return FakeCursor(self)
    def commit(self): self.commits+=1
    def rollback(self): self.rolled_back=True
    def close(self): self.closed=True


def test_import_writes_only_v2_tables():
    conn=FakeConn()
    result=import_csv_pair(CARDS_CSV,CHANGES_CSV,connector=lambda:conn)
    assert result['total']==2 and result['new']==2 and result['changes']==1
    assert conn.card_writes==2 and conn.change_writes==1
    assert conn.closed and conn.commits>=2


def test_existing_records_counted_as_unchanged():
    cards=parse_cards(CARDS_CSV)
    conn=FakeConn(existing={c['card_key']:c['record_hash'] for c in cards})
    result=import_csv_pair(CARDS_CSV, connector=lambda:conn)
    assert result['new']==0 and result['changed']==0 and result['unchanged']==2
