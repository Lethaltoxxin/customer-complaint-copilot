-- Question: Do people who write longer complaints get money back more often?
-- Why: Tests a common belief. CAREFUL: a link between two things does not prove that one causes the other.
WITH split AS (
    SELECT f.text_length, r.got_money_back,
           NTILE(4) OVER (ORDER BY f.text_length, f.complaint_id) AS length_group
    FROM fact_complaint f
    JOIN dim_response r ON r.response_key = f.response_key
)
SELECT length_group, MIN(text_length) AS shortest, MAX(text_length) AS longest,
       COUNT(*) AS complaints,
       ROUND(100 * SUM(got_money_back) / COUNT(*), 1) AS money_back_percent
FROM split
GROUP BY length_group
ORDER BY length_group;
