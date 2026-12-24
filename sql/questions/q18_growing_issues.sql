-- Question: Which issues grew most, as a share of complaints, from May to June?
-- Why: An early version of the spike alerts in Stage 3. Shares are used because monthly totals differ.
WITH shares AS (
    SELECT i.issue,
           100 * SUM(d.month_number = 5) / (SELECT COUNT(*) FROM fact_complaint x JOIN dim_date y
               ON y.date_key = x.received_date_key WHERE y.month_number = 5) AS may_share,
           100 * SUM(d.month_number = 6) / (SELECT COUNT(*) FROM fact_complaint x JOIN dim_date y
               ON y.date_key = x.received_date_key WHERE y.month_number = 6) AS june_share
    FROM fact_complaint f
    JOIN dim_issue i ON i.issue_key = f.issue_key
    JOIN dim_date d  ON d.date_key = f.received_date_key
    GROUP BY i.issue
)
SELECT issue, ROUND(may_share, 2) AS may_share_percent, ROUND(june_share, 2) AS june_share_percent,
       ROUND(june_share - may_share, 2) AS change_in_points
FROM shares
ORDER BY june_share - may_share DESC, issue
LIMIT 10;
