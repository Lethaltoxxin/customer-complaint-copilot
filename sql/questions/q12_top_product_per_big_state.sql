-- Question: In the 10 biggest states, which product leads and how strongly?
-- Why: Shows whether every region has the same main problem.
WITH big_states AS (
    SELECT f.state_key, COUNT(*) AS state_total
    FROM fact_complaint f
    JOIN dim_state s ON s.state_key = f.state_key
    WHERE s.state <> 'Not given'
    GROUP BY f.state_key, s.state
    ORDER BY state_total DESC, s.state
    LIMIT 10
), ranked AS (
    SELECT s.state, p.product, b.state_total, COUNT(*) AS complaints,
           ROW_NUMBER() OVER (PARTITION BY s.state ORDER BY COUNT(*) DESC, p.product) AS position
    FROM fact_complaint f
    JOIN big_states b  ON b.state_key = f.state_key
    JOIN dim_state s   ON s.state_key = f.state_key
    JOIN dim_product p ON p.product_key = f.product_key
    GROUP BY s.state, p.product, b.state_total
)
SELECT state, product AS top_product, complaints,
       ROUND(100 * complaints / state_total, 1) AS share_of_state_percent
FROM ranked
WHERE position = 1
ORDER BY state_total DESC, state;
