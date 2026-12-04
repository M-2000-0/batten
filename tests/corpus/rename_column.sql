-- running code reads the old name
ALTER TABLE customers
    RENAME COLUMN email TO email_address;
