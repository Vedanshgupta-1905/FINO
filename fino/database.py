"""Local MySQL persistence. Development is a single local profile, not public multi-user login."""
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _settings():
    return dict(host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                port=int(os.getenv("MYSQL_PORT", "3306")),
                user=os.getenv("MYSQL_USER", "root"),
                password=os.getenv("MYSQL_PASSWORD", ""),
                connection_timeout=8, charset="utf8mb4")


def connect(with_db=True):
    import mysql.connector
    settings = _settings()
    if with_db:
        settings["database"] = "fino"
    return mysql.connector.connect(**settings)


SCHEMA = [
    """CREATE TABLE IF NOT EXISTS manual_transactions (
       id INT AUTO_INCREMENT PRIMARY KEY,
       transaction_date DATE NOT NULL,
       merchant_name VARCHAR(200) NOT NULL,
       transaction_description VARCHAR(1000) NOT NULL DEFAULT '',
       transaction_amount DECIMAL(12,2) NOT NULL,
       expense_category VARCHAR(100) NOT NULL,
       ml_category VARCHAR(100) NOT NULL,
       ml_confidence DOUBLE NOT NULL DEFAULT 0,
       payment_method VARCHAR(80) NOT NULL,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
       INDEX ix_transaction_date(transaction_date)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS budget_settings (
       id TINYINT PRIMARY KEY,
       daily_limit DECIMAL(12,2) NOT NULL DEFAULT 1000
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS owned_cards (
       card_id VARCHAR(50) PRIMARY KEY,
       added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


def initialize():
    """Create local fino database and required tables. Requires CREATE DATABASE permission."""
    root = connect(with_db=False)
    try:
        cur = root.cursor()
        cur.execute("CREATE DATABASE IF NOT EXISTS fino CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cur.close()
    finally:
        root.close()
    conn = connect()
    try:
        cur = conn.cursor()
        for sql in SCHEMA:
            cur.execute(sql)
        cur.execute("INSERT IGNORE INTO budget_settings(id, daily_limit) VALUES (1, 1000)")
        conn.commit()
        cur.close()
    finally:
        conn.close()


def execute(sql, params=(), fetch=False):
    conn = connect()
    try:
        cur = conn.cursor(dictionary=fetch)
        cur.execute(sql, params)
        if fetch:
            rows = cur.fetchall()
        else:
            conn.commit()
            rows = cur.lastrowid
        cur.close()
        return rows
    finally:
        conn.close()


def get_budget():
    rows = execute("SELECT daily_limit FROM budget_settings WHERE id=1", fetch=True)
    return float(rows[0]["daily_limit"]) if rows else 1000.0


def save_budget(value):
    execute("INSERT INTO budget_settings(id,daily_limit) VALUES(1,%s) ON DUPLICATE KEY UPDATE daily_limit=VALUES(daily_limit)", (float(value),))


def add_transaction(transaction_date, merchant, description, amount, category, ml_category, confidence, payment):
    return execute("""INSERT INTO manual_transactions(transaction_date,merchant_name,transaction_description,
       transaction_amount,expense_category,ml_category,ml_confidence,payment_method)
       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", (transaction_date, merchant, description, amount,
                                              category, ml_category, confidence, payment))


def list_transactions():
    rows = execute("""SELECT id,transaction_date,merchant_name,transaction_description,
    transaction_amount,expense_category,ml_category,ml_confidence,payment_method
    FROM manual_transactions ORDER BY transaction_date DESC,id DESC""", fetch=True)
    columns = ["id", "transaction_date", "merchant_name", "transaction_description", "transaction_amount",
               "expense_category", "ml_category", "ml_confidence", "payment_method"]
    df = pd.DataFrame(rows, columns=columns)
    if not df.empty:
        df["transaction_amount"] = df["transaction_amount"].astype(float)
        df["ml_confidence"] = df["ml_confidence"].astype(float)
        df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    return df


def update_category(transaction_id, category):
    execute("UPDATE manual_transactions SET expense_category=%s WHERE id=%s", (category, int(transaction_id)))


def delete_transaction(transaction_id):
    execute("DELETE FROM manual_transactions WHERE id=%s", (int(transaction_id),))


def owned_cards():
    return {r["card_id"] for r in execute("SELECT card_id FROM owned_cards", fetch=True)}


def set_owned_cards(ids):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM owned_cards")
        if ids:
            cur.executemany("INSERT INTO owned_cards(card_id) VALUES(%s)", [(i,) for i in ids])
        conn.commit()
        cur.close()
    finally:
        conn.close()
