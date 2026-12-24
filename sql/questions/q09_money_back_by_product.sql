-- Question: For which products do customers most often get money back?
-- Why: Sets fair expectations when we draft replies later.
SELECT p.product, COUNT(*) AS complaints,
       ROUND(100 * SUM(r.got_money_back) / COUNT(*), 1) AS money_back_percent
FROM fact_complaint f
JOIN dim_product p  ON p.product_key = f.product_key
JOIN dim_response r ON r.response_key = f.response_key
GROUP BY p.product
ORDER BY SUM(r.got_money_back) / COUNT(*) DESC, p.product;
