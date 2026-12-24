-- Question: Which companies reply late most often (at least 30 complaints)?
-- Why: Late replies are a service failure. The minimum of 30 stops tiny companies from topping the list by chance.
SELECT c.company_name, COUNT(*) AS complaints,
       SUM(f.is_timely = 0)                               AS late_replies,
       ROUND(100 * SUM(f.is_timely = 0) / COUNT(*), 1)    AS late_percent
FROM fact_complaint f
JOIN dim_company c ON c.company_key = f.company_key
GROUP BY c.company_name
HAVING COUNT(*) >= 30
ORDER BY SUM(f.is_timely = 0) / COUNT(*) DESC, c.company_name
LIMIT 10;
