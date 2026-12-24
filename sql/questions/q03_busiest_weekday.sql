-- Question: Which day of the week brings the most complaints on average?
-- Why: Helps a manager plan staff.
SELECT d.weekday_name,
       COUNT(f.complaint_id)                                           AS complaints,
       ROUND(COUNT(f.complaint_id) / COUNT(DISTINCT d.date_key), 1)    AS average_per_day
FROM dim_date d
LEFT JOIN fact_complaint f ON f.received_date_key = d.date_key
WHERE d.date_key <= (SELECT MAX(received_date_key) FROM fact_complaint)
GROUP BY d.weekday_number, d.weekday_name
ORDER BY d.weekday_number;
