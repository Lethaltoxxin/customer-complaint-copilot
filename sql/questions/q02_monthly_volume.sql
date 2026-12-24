-- Question: How many complaints came in each month, and how did that change?
-- Why: Shows workload. CAREFUL: the archive has fewer texts for July, so a July drop is not proof of fewer problems.
WITH monthly AS (
    SELECT d.year_number, d.month_number, d.month_name, COUNT(*) AS complaints
    FROM fact_complaint f
    JOIN dim_date d ON d.date_key = f.received_date_key
    GROUP BY d.year_number, d.month_number, d.month_name
)
SELECT month_name, complaints,
       complaints - LAG(complaints) OVER (ORDER BY year_number, month_number) AS change_from_last_month
FROM monthly
ORDER BY year_number, month_number;
