-- Add the new complaints in staging to the star, without touching what is already there.
-- Same rules as sql/03_load_star.sql, but only for what is missing:
-- "LEFT JOIN ... WHERE key IS NULL" means "keep only the rows with no match yet".

-- Make the calendar longer when needed, with no gaps between the old and the new days.
INSERT INTO dim_date
WITH RECURSIVE new_complaint AS (
    SELECT s.date_received, s.date_sent
    FROM stg_complaint s
    LEFT JOIN fact_complaint f ON f.complaint_id = s.complaint_id
    WHERE f.complaint_id IS NULL
), edges AS (
    SELECT LEAST(MIN(date_received), COALESCE((SELECT MIN(full_date) FROM dim_date), MIN(date_received))) AS first_day,
           GREATEST(MAX(date_sent), COALESCE((SELECT MAX(full_date) FROM dim_date), MAX(date_sent)))      AS last_day
    FROM new_complaint
), calendar AS (
    SELECT first_day AS d, last_day FROM edges WHERE first_day IS NOT NULL
    UNION ALL
    SELECT d + INTERVAL 1 DAY, last_day FROM calendar WHERE d < last_day
)
SELECT YEAR(d) * 10000 + MONTH(d) * 100 + DAY(d), d, YEAR(d), MONTH(d), MONTHNAME(d), DAY(d),
       WEEKDAY(d) + 1, DAYNAME(d), WEEKDAY(d) >= 5
FROM calendar
LEFT JOIN dim_date known ON known.full_date = calendar.d
WHERE known.date_key IS NULL;

INSERT INTO dim_company (company_name)
SELECT DISTINCT s.company
FROM stg_complaint s
LEFT JOIN dim_company c ON c.company_name = s.company
WHERE c.company_key IS NULL;

INSERT INTO dim_product (product, sub_product)
SELECT DISTINCT s.product, COALESCE(NULLIF(s.sub_product, ''), 'Not given')
FROM stg_complaint s
LEFT JOIN dim_product p ON p.product = s.product
                       AND p.sub_product = COALESCE(NULLIF(s.sub_product, ''), 'Not given')
WHERE p.product_key IS NULL;

INSERT INTO dim_issue (issue, sub_issue)
SELECT DISTINCT s.issue, COALESCE(NULLIF(s.sub_issue, ''), 'Not given')
FROM stg_complaint s
LEFT JOIN dim_issue i ON i.issue = s.issue
                     AND i.sub_issue = COALESCE(NULLIF(s.sub_issue, ''), 'Not given')
WHERE i.issue_key IS NULL;

INSERT INTO dim_state (state)
SELECT DISTINCT COALESCE(NULLIF(s.state, ''), 'Not given')
FROM stg_complaint s
LEFT JOIN dim_state st ON st.state = COALESCE(NULLIF(s.state, ''), 'Not given')
WHERE st.state_key IS NULL;

INSERT INTO dim_response (company_response, public_response, got_money_back)
SELECT DISTINCT s.company_response, COALESCE(NULLIF(s.public_response, ''), 'Not given'),
       s.company_response = 'Closed with monetary relief'
FROM stg_complaint s
LEFT JOIN dim_response r ON r.company_response = s.company_response
                        AND r.public_response = COALESCE(NULLIF(s.public_response, ''), 'Not given')
WHERE r.response_key IS NULL;

INSERT INTO fact_complaint
SELECT s.complaint_id, received.date_key, sent.date_key,
       c.company_key, p.product_key, i.issue_key, st.state_key, r.response_key,
       s.timely_response = 'Yes',
       s.tags LIKE '%Servicemember%',
       s.tags LIKE '%Older American%',
       DATEDIFF(s.date_sent, s.date_received),
       CHAR_LENGTH(s.narrative)
FROM stg_complaint s
LEFT JOIN fact_complaint f ON f.complaint_id = s.complaint_id
JOIN dim_date received ON received.full_date = s.date_received
JOIN dim_date sent     ON sent.full_date = s.date_sent
JOIN dim_company c     ON c.company_name = s.company
JOIN dim_product p     ON p.product = s.product
                      AND p.sub_product = COALESCE(NULLIF(s.sub_product, ''), 'Not given')
JOIN dim_issue i       ON i.issue = s.issue
                      AND i.sub_issue = COALESCE(NULLIF(s.sub_issue, ''), 'Not given')
JOIN dim_state st      ON st.state = COALESCE(NULLIF(s.state, ''), 'Not given')
JOIN dim_response r    ON r.company_response = s.company_response
                      AND r.public_response = COALESCE(NULLIF(s.public_response, ''), 'Not given')
WHERE f.complaint_id IS NULL;

INSERT INTO complaint_text
SELECT s.complaint_id, s.narrative, SHA2(s.narrative, 256)
FROM stg_complaint s
JOIN fact_complaint f      ON f.complaint_id = s.complaint_id
LEFT JOIN complaint_text t ON t.complaint_id = s.complaint_id
WHERE t.complaint_id IS NULL;
