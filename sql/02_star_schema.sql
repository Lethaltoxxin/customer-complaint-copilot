-- STAR SCHEMA: one fact table in the middle, dimension tables around it.
-- fact_complaint = the events. dim_* = the who / what / where / when.
DROP TABLE IF EXISTS complaint_text;
DROP TABLE IF EXISTS fact_complaint;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_company;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_issue;
DROP TABLE IF EXISTS dim_state;
DROP TABLE IF EXISTS dim_response;

CREATE TABLE dim_date (
    date_key     INT UNSIGNED NOT NULL PRIMARY KEY,   -- 20260531 means 31 May 2026
    full_date    DATE         NOT NULL UNIQUE,
    year_number  SMALLINT     NOT NULL,
    month_number TINYINT      NOT NULL,
    month_name   VARCHAR(10)  NOT NULL,
    day_number   TINYINT      NOT NULL,
    weekday_number TINYINT    NOT NULL,               -- 1 = Monday ... 7 = Sunday
    weekday_name VARCHAR(10)  NOT NULL,
    is_weekend   BOOLEAN      NOT NULL
);

CREATE TABLE dim_company (
    company_key  INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE dim_product (
    product_key  INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    product      VARCHAR(100) NOT NULL,
    sub_product  VARCHAR(100) NOT NULL,
    UNIQUE (product, sub_product)
);

CREATE TABLE dim_issue (
    issue_key    INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    issue        VARCHAR(150) NOT NULL,
    sub_issue    VARCHAR(200) NOT NULL,
    UNIQUE (issue, sub_issue)
);

CREATE TABLE dim_state (
    state_key    INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    state        VARCHAR(50)  NOT NULL UNIQUE
);

CREATE TABLE dim_response (
    response_key       INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    company_response   VARCHAR(60)  NOT NULL,
    public_response    VARCHAR(200) NOT NULL,
    got_money_back     BOOLEAN      NOT NULL,
    UNIQUE (company_response, public_response)
);

-- Grain (what one row means): one complaint.
CREATE TABLE fact_complaint (
    complaint_id      INT UNSIGNED NOT NULL PRIMARY KEY,
    received_date_key INT UNSIGNED NOT NULL,
    sent_date_key     INT UNSIGNED NOT NULL,
    company_key       INT UNSIGNED NOT NULL,
    product_key       INT UNSIGNED NOT NULL,
    issue_key         INT UNSIGNED NOT NULL,
    state_key         INT UNSIGNED NOT NULL,
    response_key      INT UNSIGNED NOT NULL,
    is_timely         BOOLEAN      NOT NULL,
    is_servicemember  BOOLEAN      NOT NULL,
    is_older_american BOOLEAN      NOT NULL,
    days_to_send      SMALLINT     NOT NULL,
    text_length       INT UNSIGNED NOT NULL,
    FOREIGN KEY (received_date_key) REFERENCES dim_date (date_key),
    FOREIGN KEY (sent_date_key)     REFERENCES dim_date (date_key),
    FOREIGN KEY (company_key)       REFERENCES dim_company (company_key),
    FOREIGN KEY (product_key)       REFERENCES dim_product (product_key),
    FOREIGN KEY (issue_key)         REFERENCES dim_issue (issue_key),
    FOREIGN KEY (state_key)         REFERENCES dim_state (state_key),
    FOREIGN KEY (response_key)      REFERENCES dim_response (response_key)
);

-- The long text lives in its own table so that reports stay fast.
CREATE TABLE complaint_text (
    complaint_id INT UNSIGNED NOT NULL PRIMARY KEY,
    narrative    MEDIUMTEXT   NOT NULL,
    text_hash    CHAR(64)     NOT NULL,               -- fingerprint: same text = same hash
    INDEX (text_hash),
    FOREIGN KEY (complaint_id) REFERENCES fact_complaint (complaint_id)
);
