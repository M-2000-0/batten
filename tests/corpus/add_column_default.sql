-- old PostgreSQL rewrites the table to materialize this default
ALTER TABLE invoices
    ADD COLUMN currency text DEFAULT 'usd';
