-- backfill customer_id first, then validate the CHECK constraint
ALTER TABLE orders
    ALTER COLUMN customer_id
    SET NOT NULL;
