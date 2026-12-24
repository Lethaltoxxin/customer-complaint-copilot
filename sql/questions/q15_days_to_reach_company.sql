-- Question: How many days does a complaint wait before it is sent to the company?
-- Why: Waiting time is part of the customer's experience.
SELECT CASE WHEN days_to_send = 0 THEN '1. same day'
            WHEN days_to_send <= 7 THEN '2. 1 to 7 days'
            WHEN days_to_send <= 30 THEN '3. 8 to 30 days'
            ELSE '4. more than 30 days' END AS waiting_time,
       COUNT(*) AS complaints,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_percent
FROM fact_complaint
GROUP BY waiting_time
ORDER BY waiting_time;
