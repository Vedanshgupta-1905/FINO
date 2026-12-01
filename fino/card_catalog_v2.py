"""FINO V2: licensed public Indian credit-card catalog in local MySQL.

Upstream: India Card Catalog, m16s.in/data/ (CC BY 4.0).
The upstream's 'issuer' field verification status is NOT independent FINO verification.
The 8-card reward engine in fino/cards.py is intentionally never changed by sync.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable
from urllib.parse import urlparse

CATALOG_CSV_URL = 'https://m16s.in/data/cards.csv'
CHANGES_CSV_URL = 'https://m16s.in/data/changes.csv'
SOURCE_PAGE = 'https://m16s.in/data/'
ATTRIBUTION = 'India Card Catalog, m16s.in (Saurabh Garg), CC BY 4.0; adapted for FINO.'
MAX_CSV_BYTES = 9_000_000


class CatalogError(ValueError):
    """Bad or unsupported CSV data, or a network/source problem."""


def _str(value: Any, max_chars=15000) -> str:
    if value is None:
        return ''
    return str(value).strip()[:max_chars]


def _url(value: Any) -> str:
    value = _str(value, 2000)
    parts = urlparse(value)
    return value if parts.scheme in ('http', 'https') and parts.netloc else ''


def _date(value: Any) -> str | None:
    value = _str(value, 40)
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None


def _decimal(value: Any) -> Decimal | None:
    value = _str(value, 80).replace('₹', '').replace(',', '').replace('Rs.', '').strip()
    if value in ('', '-', '—', 'N/A', 'NA', 'null', 'None'):
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and abs(amount) < Decimal('9999999999') else None


def _fingerprint(raw: dict) -> str:
    text = json.dumps(raw, sort_keys=True, ensure_ascii=False, default=str, separators=(',', ':'))
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _decode_csv(source: bytes | str, required: set[str]) -> list[dict[str, str]]:
    if isinstance(source, bytes):
        if len(source) > MAX_CSV_BYTES:
            raise CatalogError('CSV exceeds the 9 MB safety limit.')
        try:
            text = source.decode('utf-8-sig')
        except UnicodeDecodeError as exc:
            raise CatalogError('Expected UTF-8 CSV from the source.') from exc
    else:
        text = source.lstrip('\ufeff')
        if len(text.encode('utf-8')) > MAX_CSV_BYTES:
            raise CatalogError('CSV exceeds the 9 MB safety limit.')
    stream = io.StringIO(text, newline='')
    reader = csv.DictReader(stream)
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise CatalogError('Unexpected CSV columns. Need: ' + ', '.join(sorted(required)))
    result = []
    for row in reader:
        if not row or not any(row.values()):
            continue
        if None in row:  # malformed CSV with too many columns
            raise CatalogError('A CSV row contains too many columns.')
        result.append({key: _str(value) for key, value in row.items()})
    return result


def _status(row: dict, field: str) -> str:
    # Source CSV has status per field. Be tolerant of both possible heading conventions.
    s = _str(row.get(field + '_status') or row.get('_status_' + field)).lower()
    if s in ('issuer', 'unverified', 'not found'):
        return s
    return 'not provided'


def parse_cards(source: bytes | str) -> list[dict]:
    """Strict CSV parse; never invent blank fees or card terms."""
    rows = _decode_csv(source, {'id', 'issuer', 'card_name'})
    parsed = []
    seen = set()
    for row in rows:
        identifier = _str(row.get('id'), 80)
        name = _str(row.get('card_name'), 500)
        issuer = _str(row.get('issuer'), 400)
        if not identifier or not name or not issuer:
            continue
        key = f'm16s:{identifier}'
        if key in seen:
            raise CatalogError(f'Duplicate card id: {identifier}')
        seen.add(key)
        quality = _str(row.get('source_quality'), 40).lower()
        if quality not in ('primary', 'mixed', 'aggregator'):
            quality = 'unspecified'
        raw = {k: v for k, v in row.items() if k}
        # Preserve upstream field status for transparency; empty means UNKNOWN, not zero.
        parsed.append({
            'card_key': key, 'name': name, 'issuer': issuer,
            'segment': _str(row.get('segment'), 80),
            'card_type': _str(row.get('card_type'), 300),
            'availability': _str(row.get('status'), 80),
            'joining_fee': _decimal(row.get('joining_fee')),
            'annual_fee': _decimal(row.get('annual_fee')),
            'waiver_spend': _decimal(row.get('fee_waiver_spend')),
            'reward_currency': _str(row.get('reward_currency'), 300),
            'base_earn': _str(row.get('base_earn'), 5000),
            'base_return_pct': _decimal(row.get('base_return_pct')),
            'accelerated_earn': _str(row.get('accelerated_earn'), 8000),
            'reward_caps': _str(row.get('reward_caps'), 8000),
            'reward_exclusions': _str(row.get('reward_exclusions'), 8000),
            'eligibility': _str(row.get('eligibility'), 8000),
            'reward_notes': _str(row.get('reward_notes'), 8000),
            'source_quality': quality,
            'date_read': _date(row.get('date_read')),
            'catalog_url': _url(row.get('url')),
            'issuer_url': _url(row.get('source_product_page')),
            'terms_url': _url(row.get('source_mitc_or_tnc')),
            'unverified_fields': _str(row.get('unverified_fields'), 8000),
            'field_status_json': json.dumps({f: _status(row, f) for f in (
                'annual_fee', 'joining_fee', 'base_return_pct', 'reward_caps',
                'reward_exclusions', 'eligibility')}, ensure_ascii=False),
            'raw_json': json.dumps(raw, ensure_ascii=False),
            'record_hash': _fingerprint(raw),
        })
    if not parsed:
        raise CatalogError('No valid cards found in CSV.')
    return parsed


def parse_changes(source: bytes | str) -> list[dict]:
    rows = _decode_csv(source, {'change_id', 'title', 'summary'})
    parsed = []
    seen = set()
    for row in rows:
        original = {k: v for k, v in row.items() if k}
        key = _fingerprint(original)
        if key in seen:
            continue
        seen.add(key)
        parsed.append({
            'change_key': key,
            'source_change_id': _str(row.get('change_id'), 100),
            'card_key': 'm16s:' + _str(row.get('card_id'), 80) if row.get('card_id') else '',
            'card_name': _str(row.get('card_name'), 500),
            'issuer': _str(row.get('bank'), 400),
            'change_type': _str(row.get('change_type'), 60),
            'area': _str(row.get('area'), 100),
            'announced': _date(row.get('announced')),
            'effective': _date(row.get('effective')),
            'title': _str(row.get('title'), 1000),
            'summary': _str(row.get('summary'), 12000),
            'source_url': _url(row.get('source_url')),
            'retrieved': _date(row.get('retrieved')),
        })
    return parsed


def _fetch_csv(url: str, get=None) -> bytes:
    """Allowlisted HTTPS source; bounded response. Requests installed with FINO V2."""
    if url not in (CATALOG_CSV_URL, CHANGES_CSV_URL):
        raise CatalogError('Unknown data source URL')
    if get is None:
        import requests
        get = requests.get
    try:
        response = get(url, timeout=(8, 55), headers={'User-Agent': 'FINO-Student-Research/2.0 (source attribution in application)'})
        response.raise_for_status()
        content = response.content
    except Exception as exc:
        raise CatalogError(f'Could not download {url}: {exc}') from exc
    if len(content) > MAX_CSV_BYTES:
        raise CatalogError('Source exceeded safety limit')
    return content


def download_public_catalog(get=None) -> tuple[bytes, bytes]:
    """Download both files BEFORE touching MySQL; failed network leaves current data intact."""
    return _fetch_csv(CATALOG_CSV_URL, get=get), _fetch_csv(CHANGES_CSV_URL, get=get)


CATALOG_TABLES = [
    """CREATE TABLE IF NOT EXISTS card_catalog_v2 (
        card_key VARCHAR(110) PRIMARY KEY,
        card_name VARCHAR(500) NOT NULL,
        issuer VARCHAR(400) NOT NULL,
        segment VARCHAR(80), card_type VARCHAR(300), availability VARCHAR(80),
        joining_fee DECIMAL(14,2) NULL, annual_fee DECIMAL(14,2) NULL,
        waiver_spend DECIMAL(14,2) NULL, base_return_pct DECIMAL(9,3) NULL,
        reward_currency VARCHAR(300), base_earn TEXT, accelerated_earn TEXT,
        reward_caps TEXT, reward_exclusions TEXT, eligibility TEXT, reward_notes TEXT,
        source_quality VARCHAR(40), date_read DATE NULL, catalog_url TEXT,
        issuer_url TEXT, terms_url TEXT, unverified_fields TEXT,
        field_status_json TEXT, raw_json LONGTEXT,
        record_hash CHAR(64) NOT NULL, last_synced DATETIME NOT NULL,
        changed_at DATETIME NOT NULL,
        INDEX idx_issuer (issuer(120)), INDEX idx_status (availability),
        INDEX idx_quality (source_quality)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS card_changes_v2 (
        change_key CHAR(64) PRIMARY KEY, source_change_id VARCHAR(100),
        card_key VARCHAR(110), card_name VARCHAR(500), issuer VARCHAR(400),
        change_type VARCHAR(60), area VARCHAR(100), announced DATE NULL,
        effective DATE NULL, title VARCHAR(1000), summary TEXT,
        source_url TEXT, retrieved DATE NULL, last_synced DATETIME NOT NULL,
        INDEX idx_effective(effective), INDEX idx_issuer(issuer(120))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS card_sync_runs_v2 (
        id BIGINT AUTO_INCREMENT PRIMARY KEY, synced_at DATETIME NOT NULL,
        status VARCHAR(30) NOT NULL, cards_seen INT NOT NULL DEFAULT 0,
        cards_new INT NOT NULL DEFAULT 0, cards_changed INT NOT NULL DEFAULT 0,
        changes_seen INT NOT NULL DEFAULT 0,
        source_label VARCHAR(120) NOT NULL, error_message VARCHAR(1000)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


def _connect():
    from fino import database
    return database.connect()


def ensure_tables(conn):
    cur = conn.cursor()
    try:
        for ddl in CATALOG_TABLES:
            cur.execute(ddl)
        conn.commit()
    finally:
        cur.close()


def sync_catalog(cards: list[dict], changes: list[dict], *, source_label='m16s.in', connector=None) -> dict:
    """Upsert a snapshot safely; no existing rows deleted and original FINO tables untouched.

    Datasets are parsed/validated before any SQL is executed. A transient error
    during upsert rolls back all changes. Local MySQL server must be running.
    """
    if not cards:
        raise CatalogError('No cards to import')
    conn = connector() if connector else _connect()
    try:
        ensure_tables(conn)
        cur = conn.cursor()
        timestamp = datetime.now().replace(microsecond=0)
        try:
            cur.execute('SELECT card_key, record_hash FROM card_catalog_v2')
            previous = {key: sha for key, sha in cur.fetchall()}
            new = changed = 0
            for c in cards:
                if c['card_key'] not in previous:
                    new += 1
                elif previous[c['card_key']] != c['record_hash']:
                    changed += 1
                values = (
                    c['card_key'], c['name'], c['issuer'], c['segment'], c['card_type'],
                    c['availability'], c['joining_fee'], c['annual_fee'], c['waiver_spend'],
                    c['base_return_pct'], c['reward_currency'], c['base_earn'],
                    c['accelerated_earn'], c['reward_caps'], c['reward_exclusions'],
                    c['eligibility'], c['reward_notes'], c['source_quality'], c['date_read'],
                    c['catalog_url'], c['issuer_url'], c['terms_url'],
                    c['unverified_fields'], c['field_status_json'], c['raw_json'],
                    c['record_hash'], timestamp, timestamp,
                )
                cur.execute("""INSERT INTO card_catalog_v2
                    (card_key,card_name,issuer,segment,card_type,availability,
                     joining_fee,annual_fee,waiver_spend,base_return_pct,
                     reward_currency,base_earn,accelerated_earn,reward_caps,
                     reward_exclusions,eligibility,reward_notes,source_quality,
                     date_read,catalog_url,issuer_url,terms_url,unverified_fields,
                     field_status_json,raw_json,record_hash,last_synced,changed_at)
                    VALUES (""" + ','.join(['%s']*28) + ") ON DUPLICATE KEY UPDATE " +
                    ','.join(f'{field}=VALUES({field})' for field in (
                        'card_name','issuer','segment','card_type','availability','joining_fee',
                        'annual_fee','waiver_spend','base_return_pct','reward_currency','base_earn',
                        'accelerated_earn','reward_caps','reward_exclusions','eligibility',
                        'reward_notes','source_quality','date_read','catalog_url','issuer_url',
                        'terms_url','unverified_fields','field_status_json','raw_json',
                        'last_synced')) +
                    ',changed_at=IF(record_hash<>VALUES(record_hash),VALUES(changed_at),changed_at)' +
                    ',record_hash=VALUES(record_hash)',
                    values)
            for item in changes:
                cur.execute("""INSERT INTO card_changes_v2
                    (change_key,source_change_id,card_key,card_name,issuer,change_type,
                     area,announced,effective,title,summary,source_url,retrieved,last_synced)
                     VALUES (""" + ','.join(['%s']*14) + ") ON DUPLICATE KEY UPDATE last_synced=VALUES(last_synced)",
                    (item['change_key'],item['source_change_id'],item['card_key'],item['card_name'],
                     item['issuer'],item['change_type'],item['area'],item['announced'],
                     item['effective'],item['title'],item['summary'],item['source_url'],
                     item['retrieved'],timestamp))
            cur.execute("""INSERT INTO card_sync_runs_v2
                (synced_at,status,cards_seen,cards_new,cards_changed,changes_seen,source_label)
                VALUES (%s,'success',%s,%s,%s,%s,%s)""",
                (timestamp,len(cards),new,changed,len(changes),source_label[:120]))
            conn.commit()
            return {'total':len(cards),'new':new,'changed':changed,
                    'unchanged':len(cards)-new-changed,'changes':len(changes),'synced_at':timestamp}
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        conn.close()


def import_csv_pair(cards_data: bytes | str, changes_data: bytes | str | None = None,
                    *, connector=None, source_label='m16s.in') -> dict:
    cards = parse_cards(cards_data)
    changes = parse_changes(changes_data) if changes_data is not None else []
    return sync_catalog(cards, changes, source_label=source_label, connector=connector)


def sync_online(*, get=None, connector=None) -> dict:
    cards_csv, changes_csv = download_public_catalog(get=get)
    return import_csv_pair(cards_csv, changes_csv, connector=connector, source_label='m16s.in (live)')


def _query(sql: str, args=(), *, one=False):
    conn = _connect()
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, args)
            return cur.fetchone() if one else cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()


def catalog_summary() -> dict:
    row = _query('SELECT COUNT(*) AS total, COUNT(DISTINCT issuer) AS issuers FROM card_catalog_v2', one=True)
    sync = _query("SELECT synced_at, cards_seen, cards_new, cards_changed, changes_seen FROM card_sync_runs_v2 WHERE status='success' ORDER BY id DESC LIMIT 1", one=True)
    return {'total':row['total'], 'issuers':row['issuers'], 'sync':sync}


def issuers() -> list[str]:
    rows = _query('SELECT DISTINCT issuer FROM card_catalog_v2 ORDER BY issuer')
    return [r['issuer'] for r in rows]


def search_cards(search='', issuer='', availability='', quality='', page=1, page_size=15) -> dict:
    page_size = max(1,min(int(page_size),30))
    page = max(1,int(page))
    filters = []
    args: list[Any] = []
    if search.strip():
        filters.append('(card_name LIKE %s OR issuer LIKE %s OR card_type LIKE %s)')
        term = '%' + search.strip()[:100].replace('%', '\\%').replace('_', '\\_') + '%'
        args.extend([term]*3)
    if issuer:
        filters.append('issuer=%s');args.append(issuer)
    if availability:
        filters.append('availability=%s');args.append(availability)
    if quality:
        filters.append('source_quality=%s');args.append(quality)
    clause = ' WHERE '+' AND '.join(filters) if filters else ''
    total = _query('SELECT COUNT(*) AS n FROM card_catalog_v2'+clause, tuple(args), one=True)['n']
    rows = _query('''SELECT card_key,card_name,issuer,availability,annual_fee,
        joining_fee,base_return_pct,source_quality,date_read,card_type,
        catalog_url,issuer_url FROM card_catalog_v2''' + clause +
        ' ORDER BY issuer,card_name LIMIT %s OFFSET %s',
        tuple(args+[page_size, (page-1)*page_size]))
    return {'total':total,'page':page,'pages':max(1,(total+page_size-1)//page_size),'rows':rows}


def card_options() -> list[dict]:
    """Card identifiers and names for a side-by-side comparison selector."""
    return _query('SELECT card_key,card_name,issuer FROM card_catalog_v2 ORDER BY issuer,card_name')


def card_detail(card_key: str) -> dict | None:
    return _query('SELECT * FROM card_catalog_v2 WHERE card_key=%s', (card_key,), one=True)


def recent_changes(*, search='', limit=100) -> list[dict]:
    args = []
    clause = ''
    if search.strip():
        clause = 'WHERE (card_name LIKE %s OR issuer LIKE %s OR title LIKE %s)'
        term = '%'+search.strip()[:100]+'%'
        args = [term]*3
    sql = ('SELECT change_key,card_name,issuer,change_type,area,effective,announced,'
           'title,summary,source_url,retrieved FROM card_changes_v2 ' + clause +
           ' ORDER BY COALESCE(effective,announced) DESC LIMIT %s')
    return _query(sql,tuple(args+[max(1,min(int(limit),200))]))
