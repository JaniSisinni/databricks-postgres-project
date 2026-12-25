SELECT COUNT(*) AS violation_count
FROM main.default.company_products_sale
WHERE quantity > 0 AND confirmation <> 'OK'
HAVING COUNT(*) = 0;
