-- type change that rewrites the whole table
ALTER TABLE accounts
    ALTER COLUMN balance TYPE numeric(12, 2);
