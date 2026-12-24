-- STAGING: a waiting room. Rows land here exactly as they came from the file.
DROP TABLE IF EXISTS stg_complaint;

CREATE TABLE stg_complaint (
    complaint_id      INT UNSIGNED NOT NULL PRIMARY KEY,
    date_received     DATE         NOT NULL,
    product           VARCHAR(100) NOT NULL,
    sub_product       VARCHAR(100) NOT NULL,
    issue             VARCHAR(150) NOT NULL,
    sub_issue         VARCHAR(200) NOT NULL,
    narrative         MEDIUMTEXT   NOT NULL,
    public_response   VARCHAR(200) NOT NULL,
    company           VARCHAR(150) NOT NULL,
    state             VARCHAR(50)  NOT NULL,
    zip_code          VARCHAR(10)  NOT NULL,
    tags              VARCHAR(60)  NOT NULL,
    submitted_via     VARCHAR(30)  NOT NULL,
    date_sent         DATE         NOT NULL,
    company_response  VARCHAR(60)  NOT NULL,
    timely_response   VARCHAR(3)   NOT NULL
);
