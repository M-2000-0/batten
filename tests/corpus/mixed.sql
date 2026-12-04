-- mixed migration: some safe, some not
CREATE INDEX CONCURRENTLY idx_a ON a (id);

ALTER TABLE a
    ADD COLUMN label text;

ALTER TABLE a DROP COLUMN legacy;

ALTER TABLE a RENAME COLUMN label TO title;

ALTER TABLE a ALTER COLUMN id TYPE bigint;

CREATE INDEX idx_b ON b (id);
