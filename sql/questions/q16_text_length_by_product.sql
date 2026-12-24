-- Question: Which products get the longest complaints?
-- Why: Longer text takes longer to read, and costs more when an AI reads it in Stage 3.
SELECT p.product, COUNT(*) AS complaints,
       ROUND(AVG(f.text_length)) AS average_characters,
       MAX(f.text_length)        AS longest_characters
FROM fact_complaint f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product
ORDER BY AVG(f.text_length) DESC, p.product;
