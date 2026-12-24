SELECT
    c.name AS customer,
    c.industry,
    SUM(f.amount) AS revenue,
    RANK() OVER (ORDER BY SUM(f.amount) DESC) AS rank
FROM fact_invoice_line AS f
JOIN dim_customer AS c USING (customer_key)
GROUP BY c.name, c.industry
ORDER BY revenue DESC, customer;
