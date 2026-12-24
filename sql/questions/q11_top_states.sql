-- Question: Which 10 states send the most complaints?
-- Why: Useful for regional teams. CAREFUL: these are raw counts, and big states have more people.
SELECT s.state, COUNT(*) AS complaints,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM fact_complaint), 1) AS share_percent
FROM fact_complaint f
JOIN dim_state s ON s.state_key = f.state_key
WHERE s.state <> 'Not given'
GROUP BY s.state
ORDER BY complaints DESC, s.state
LIMIT 10;
