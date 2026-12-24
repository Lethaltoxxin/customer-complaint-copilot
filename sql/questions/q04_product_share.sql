-- Question: Which products get the most complaints, and what share is each?
-- Why: Tells managers where to look first.
SELECT p.product, COUNT(*) AS complaints,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_percent
FROM fact_complaint f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product
ORDER BY complaints DESC, p.product;
