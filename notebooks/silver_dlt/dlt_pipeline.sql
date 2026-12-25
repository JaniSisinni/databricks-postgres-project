CREATE OR REFRESH STREAMING TABLE bronze_products(
  CONSTRAINT valid_product_id EXPECT (id IS NOT NULL),
  CONSTRAINT valid_product_sale_num EXPECT (sale_num IS NOT NULL)
) AS
SELECT *
FROM STREAM read_files(
  'gs://products-dev-bronze/products',
  format => 'delta'
);

CREATE OR REFRESH STREAMING TABLE bronze_customers(
  CONSTRAINT valid_customer_id EXPECT (id IS NOT NULL),
  CONSTRAINT valid_customer_sale_num EXPECT (sale_num IS NOT NULL)
) AS
SELECT *
FROM STREAM read_files(
  'gs://products-dev-bronze/customers',
  format => 'delta'
);

CREATE OR REFRESH STREAMING TABLE bronze_purchases(
  CONSTRAINT valid_purchase_id EXPECT (id IS NOT NULL),
  CONSTRAINT valid_purchase_sale_num EXPECT (sale_num IS NOT NULL)
) AS
SELECT *
FROM STREAM read_files(
  'gs://products-dev-bronze/purchases',
  format => 'delta'
);

CREATE OR REFRESH MATERIALIZED VIEW company_products_sale(
  CONSTRAINT valid_quantity EXPECT (quantity IS NOT NULL),
  CONSTRAINT valid_confirmation EXPECT (
    confirmation IN ('OK', 'NOK')
  )
)
COMMENT 'Final Silver table combining products, customers, and purchases'
AS
SELECT
    p.sale_num,
    p.product_name,
    p.quantity,
    c.customer_name,
    c.customer_id,
    c.customer_account,
    pu.purchase_number,
    pu.product_name AS purchase_product_name,
    CURRENT_TIMESTAMP() AS event_timestamp,
    (c.customer_id + pu.purchase_number) AS purchase_value,
    CASE WHEN p.quantity > 0 THEN 'OK' ELSE 'NOK' END AS confirmation
FROM bronze_products p
LEFT JOIN bronze_customers c ON p.sale_num = c.sale_num
LEFT JOIN bronze_purchases pu ON p.sale_num = pu.sale_num;
