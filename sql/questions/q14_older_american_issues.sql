-- Question: What are the top 5 issues for older Americans, and how common are they for others?
-- Why: Helps spot problems, such as scams, that hit older people harder.
SELECT i.issue,
       SUM(f.is_older_american) AS older_american_complaints,
       ROUND(100 * SUM(f.is_older_american) / (SELECT SUM(is_older_american) FROM fact_complaint), 1)
           AS older_american_share_percent,
       ROUND(100 * SUM(f.is_older_american = 0) / (SELECT SUM(is_older_american = 0) FROM fact_complaint), 1)
           AS everyone_else_share_percent
FROM fact_complaint f
JOIN dim_issue i ON i.issue_key = f.issue_key
GROUP BY i.issue
ORDER BY older_american_complaints DESC, i.issue
LIMIT 5;
