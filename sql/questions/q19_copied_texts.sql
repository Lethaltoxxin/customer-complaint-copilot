-- Question: How many complaints share exactly the same text with another one, by product?
-- Why: Copied template letters can look like a sudden spike, so we must know about them.
WITH repeated AS (
    SELECT text_hash FROM complaint_text GROUP BY text_hash HAVING COUNT(*) > 1
)
SELECT p.product, COUNT(*) AS complaints,
       SUM(r.text_hash IS NOT NULL) AS copied_complaints,
       ROUND(100 * SUM(r.text_hash IS NOT NULL) / COUNT(*), 1) AS copied_percent
FROM fact_complaint f
JOIN dim_product p      ON p.product_key = f.product_key
JOIN complaint_text t   ON t.complaint_id = f.complaint_id
LEFT JOIN repeated r    ON r.text_hash = t.text_hash
GROUP BY p.product
ORDER BY copied_complaints DESC, p.product;
