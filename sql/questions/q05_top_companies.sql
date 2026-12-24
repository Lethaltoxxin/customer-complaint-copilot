-- Question: Which 10 companies get the most complaints, and how much of the total do they add up to?
-- Why: Shows if a few companies cause most of the work. CAREFUL: big companies have more customers.
WITH by_company AS (
    SELECT c.company_name, COUNT(*) AS complaints
    FROM fact_complaint f
    JOIN dim_company c ON c.company_key = f.company_key
    GROUP BY c.company_name
)
SELECT company_name, complaints,
       ROUND(100 * SUM(complaints) OVER (ORDER BY complaints DESC, company_name)
                 / SUM(complaints) OVER (), 1) AS running_share_percent
FROM by_company
ORDER BY complaints DESC, company_name
LIMIT 10;
