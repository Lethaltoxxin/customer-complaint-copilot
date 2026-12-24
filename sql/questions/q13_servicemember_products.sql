-- Question: Do servicemembers complain about different products than everyone else?
-- Why: This group may need its own help material.
SELECT p.product,
       ROUND(100 * SUM(f.is_servicemember) / (SELECT SUM(is_servicemember) FROM fact_complaint), 1)
           AS servicemember_share_percent,
       ROUND(100 * SUM(f.is_servicemember = 0) / (SELECT SUM(is_servicemember = 0) FROM fact_complaint), 1)
           AS everyone_else_share_percent
FROM fact_complaint f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product
ORDER BY SUM(f.is_servicemember) DESC, p.product;
