-- DROP COLUMN and RENAME COLUMN in a comment are silent
/* CREATE INDEX without CONCURRENTLY inside a block comment; ALTER TYPE too */
ALTER TABLE events ADD COLUMN note text;
SELECT 'ALTER TABLE t ALTER COLUMN c SET NOT NULL; DROP COLUMN x' AS snippet;
SELECT $body$ CREATE INDEX idx ON t (c); RENAME COLUMN a TO b $body$ AS body;
SELECT "DROP COLUMN" FROM events;
