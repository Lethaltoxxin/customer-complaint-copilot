-- Question: What is the number one issue for each product?
-- Why: A product team wants its own biggest problem, not the overall one.
WITH ranked AS (
    SELECT p.product, i.issue, COUNT(*) AS complaints,
           ROW_NUMBER() OVER (PARTITION BY p.product ORDER BY COUNT(*) DESC, i.issue) AS position
    FROM fact_complaint f
    JOIN dim_product p ON p.product_key = f.product_key
    JOIN dim_issue i   ON i.issue_key = f.issue_key
    GROUP BY p.product, i.issue
)
SELECT product, issue, complaints
FROM ranked
WHERE position = 1
ORDER BY complaints DESC, product;
