-- Question: Which products have the highest share of late replies?
-- Why: Shows whether lateness is an industry problem and not only a company one.
SELECT p.product, COUNT(*) AS complaints,
       ROUND(100 * SUM(f.is_timely = 0) / COUNT(*), 1) AS late_percent
FROM fact_complaint f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product
ORDER BY SUM(f.is_timely = 0) / COUNT(*) DESC, p.product;
