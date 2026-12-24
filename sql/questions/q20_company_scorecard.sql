-- Question: How do the 15 biggest companies compare on late replies and money back?
-- Why: One table a manager can read in ten seconds. Rank 1 = fewest late replies.
WITH score AS (
    SELECT c.company_name, COUNT(*) AS complaints,
           SUM(f.is_timely = 0) / COUNT(*)   AS late_rate,
           SUM(r.got_money_back) / COUNT(*)  AS money_back_rate
    FROM fact_complaint f
    JOIN dim_company c  ON c.company_key = f.company_key
    JOIN dim_response r ON r.response_key = f.response_key
    GROUP BY c.company_name
    ORDER BY complaints DESC, c.company_name
    LIMIT 15
)
SELECT company_name, complaints,
       ROUND(100 * late_rate, 1)       AS late_percent,
       ROUND(100 * money_back_rate, 1) AS money_back_percent,
       RANK() OVER (ORDER BY late_rate) AS on_time_rank
FROM score
ORDER BY complaints DESC, company_name;
