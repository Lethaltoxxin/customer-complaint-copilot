-- Move rows from the waiting room (staging) into the star.
-- Blank values become 'Not given' so that no complaint is silently lost in a join.
INSERT INTO dim_date
WITH RECURSIVE calendar AS (
    SELECT MIN(date_received) AS d FROM stg_complaint
    UNION ALL
    SELECT d + INTERVAL 1 DAY FROM calendar
    WHERE d < (SELECT GREATEST(MAX(date_received), MAX(date_sent)) FROM stg_complaint)
)
SELECT YEAR(d) * 10000 + MONTH(d) * 100 + DAY(d), d, YEAR(d), MONTH(d), MONTHNAME(d), DAY(d),
       WEEKDAY(d) + 1, DAYNAME(d), WEEKDAY(d) >= 5
FROM calendar;

INSERT INTO dim_company (company_name)
SELECT DISTINCT company FROM stg_complaint ORDER BY company;

INSERT INTO dim_product (product, sub_product)
SELECT DISTINCT product, COALESCE(NULLIF(sub_product, ''), 'Not given')
FROM stg_complaint ORDER BY 1, 2;

INSERT INTO dim_issue (issue, sub_issue)
SELECT DISTINCT issue, COALESCE(NULLIF(sub_issue, ''), 'Not given')
FROM stg_complaint ORDER BY 1, 2;

INSERT INTO dim_state (state)
SELECT DISTINCT COALESCE(NULLIF(state, ''), 'Not given') FROM stg_complaint ORDER BY 1;

INSERT INTO dim_response (company_response, public_response, got_money_back)
SELECT DISTINCT company_response, COALESCE(NULLIF(public_response, ''), 'Not given'),
       company_response = 'Closed with monetary relief'
FROM stg_complaint ORDER BY 1, 2;

INSERT INTO fact_complaint
SELECT s.complaint_id, received.date_key, sent.date_key,
       c.company_key, p.product_key, i.issue_key, st.state_key, r.response_key,
       s.timely_response = 'Yes',
       s.tags LIKE '%Servicemember%',
       s.tags LIKE '%Older American%',
       DATEDIFF(s.date_sent, s.date_received),
       CHAR_LENGTH(s.narrative)
FROM stg_complaint s
JOIN dim_date received ON received.full_date = s.date_received
JOIN dim_date sent     ON sent.full_date = s.date_sent
JOIN dim_company c     ON c.company_name = s.company
JOIN dim_product p     ON p.product = s.product
                      AND p.sub_product = COALESCE(NULLIF(s.sub_product, ''), 'Not given')
JOIN dim_issue i       ON i.issue = s.issue
                      AND i.sub_issue = COALESCE(NULLIF(s.sub_issue, ''), 'Not given')
JOIN dim_state st      ON st.state = COALESCE(NULLIF(s.state, ''), 'Not given')
JOIN dim_response r    ON r.company_response = s.company_response
                      AND r.public_response = COALESCE(NULLIF(s.public_response, ''), 'Not given');

INSERT INTO complaint_text
SELECT complaint_id, narrative, SHA2(narrative, 256) FROM stg_complaint;
