-- Question: Which companies give money back most often (at least 50 complaints)?
-- Why: Shows which companies settle and which only explain.
SELECT c.company_name, COUNT(*) AS complaints,
       ROUND(100 * SUM(r.got_money_back) / COUNT(*), 1) AS money_back_percent
FROM fact_complaint f
JOIN dim_company c  ON c.company_key = f.company_key
JOIN dim_response r ON r.response_key = f.response_key
GROUP BY c.company_name
HAVING COUNT(*) >= 50
ORDER BY SUM(r.got_money_back) / COUNT(*) DESC, c.company_name
LIMIT 10;
