-- REPORT VIEWS: what Power BI reads.
-- A view is a saved query that looks like a table. It stores no data of its own.
-- Why views: clear names, no waiting-room or long-text tables, and the star can change behind them.
CREATE OR REPLACE VIEW vw_complaints AS
SELECT f.complaint_id,
       received.full_date AS received_date,
       sent.full_date     AS sent_date,
       f.company_key, f.product_key, f.issue_key, f.state_key, f.response_key,
       CASE WHEN f.is_timely = 0 THEN 1 ELSE 0 END         AS is_late,
       CASE WHEN r.got_money_back = 1 THEN 1 ELSE 0 END    AS is_money_back,
       CASE WHEN copies.text_hash IS NULL THEN 0 ELSE 1 END AS is_copied_text,
       CASE WHEN f.is_servicemember = 1 THEN 'Servicemember' ELSE 'Everyone else' END AS military_group,
       CASE WHEN f.is_older_american = 1 THEN 'Older American' ELSE 'Everyone else' END AS age_group,
       -- debt_not_owed becomes 'Debt not owed', which is easier to read on a chart
       COALESCE(CONCAT(UPPER(LEFT(ai.topic, 1)), REPLACE(SUBSTRING(ai.topic, 2), '_', ' ')), 'Not labelled yet') AS ai_topic,
       COALESCE(CONCAT(UPPER(LEFT(ai.urgency, 1)), REPLACE(SUBSTRING(ai.urgency, 2), '_', ' ')), 'Not labelled yet') AS ai_urgency,
       f.days_to_send,
       f.text_length
FROM fact_complaint f
JOIN dim_date received ON received.date_key = f.received_date_key
JOIN dim_date sent     ON sent.date_key = f.sent_date_key
JOIN dim_response r    ON r.response_key = f.response_key
JOIN complaint_text t  ON t.complaint_id = f.complaint_id
LEFT JOIN (SELECT text_hash FROM complaint_text GROUP BY text_hash HAVING COUNT(*) > 1) copies
       ON copies.text_hash = t.text_hash
LEFT JOIN (SELECT complaint_id, topic, urgency,
                  ROW_NUMBER() OVER (PARTITION BY complaint_id ORDER BY created_at DESC, prompt_version DESC) AS newest
           FROM ai_label WHERE provider = 'baseline') ai
       ON ai.complaint_id = f.complaint_id AND ai.newest = 1;

CREATE OR REPLACE VIEW vw_date AS
SELECT full_date AS calendar_date, year_number, month_number, month_name,
       weekday_number, weekday_name,
       CASE WHEN is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type
FROM dim_date;

CREATE OR REPLACE VIEW vw_company AS
SELECT company_key, company_name FROM dim_company;

CREATE OR REPLACE VIEW vw_product AS
SELECT product_key, product, sub_product FROM dim_product;

CREATE OR REPLACE VIEW vw_issue AS
SELECT issue_key, issue, sub_issue FROM dim_issue;

CREATE OR REPLACE VIEW vw_state AS
SELECT state_key, state FROM dim_state;

CREATE OR REPLACE VIEW vw_response AS
SELECT response_key, company_response, public_response FROM dim_response;

-- What the AI and the people did. These stay empty until those parts have run.
CREATE OR REPLACE VIEW vw_spike_alert AS
SELECT alert_id, alert_date,
       CONCAT(UPPER(LEFT(topic, 1)), REPLACE(SUBSTRING(topic, 2), '_', ' ')) AS topic,
       observed, expected, z_score, copied_share FROM spike_alert;

CREATE OR REPLACE VIEW vw_reply_draft AS
SELECT draft_id, complaint_id, status, provider, DATE(created_at) AS created_date,
       TIMESTAMPDIFF(MINUTE, created_at, reviewed_at) AS minutes_to_review
FROM reply_draft;

CREATE OR REPLACE VIEW vw_pipeline_run AS
SELECT r.run_id, r.run_date, r.status, r.rows_read, r.rows_loaded, r.rows_rejected,
       (SELECT COUNT(*) FROM quality_result q WHERE q.run_id = r.run_id AND q.passed = 0) AS failed_checks
FROM pipeline_run r;

CREATE OR REPLACE VIEW vw_ai_call AS
SELECT call_id, DATE(called_at) AS call_date, purpose, provider, input_tokens, output_tokens,
       cost_inr, latency_ms, CASE WHEN ok = 1 THEN 0 ELSE 1 END AS is_error
FROM ai_call;
