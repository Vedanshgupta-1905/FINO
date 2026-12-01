-- FINO LOCAL DEVELOPMENT, single-user only (no internet auth)
CREATE DATABASE IF NOT EXISTS fino CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE fino;
CREATE TABLE IF NOT EXISTS manual_transactions (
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS budget_settings (
 id TINYINT PRIMARY KEY,
 daily_limit DECIMAL(12,2) NOT NULL DEFAULT 1000
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT IGNORE INTO budget_settings(id,daily_limit) VALUES(1,1000);
CREATE TABLE IF NOT EXISTS owned_cards (
 card_id VARCHAR(50) PRIMARY KEY,
 added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
