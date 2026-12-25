SELECT COUNT(*) AS violation_count
FROM main.default.company_products_sale
WHERE sale_num IS NULL
HAVING COUNT(*) = 0;
