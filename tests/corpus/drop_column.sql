-- the previous release still selects this column
ALTER TABLE events
    DROP COLUMN legacy_payload;
