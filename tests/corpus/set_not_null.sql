-- blocking lock until the whole table has been scanned
ALTER TABLE orders
    ALTER COLUMN customer_id
    SET NOT NULL;
