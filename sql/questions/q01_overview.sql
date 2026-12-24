-- Question: How big is our data: complaints, companies, products and days covered?
-- Why: Every report starts by saying what it is based on.
SELECT COUNT(*)                      AS complaints,
       COUNT(DISTINCT f.company_key) AS companies,
       COUNT(DISTINCT p.product)     AS products,
       MIN(d.full_date)              AS first_day,
       MAX(d.full_date)              AS last_day
FROM fact_complaint f
JOIN dim_product p ON p.product_key = f.product_key
JOIN dim_date d    ON d.date_key = f.received_date_key;
