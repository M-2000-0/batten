-- multi-action ALTER TABLE: the DEFAULT belongs to `b`, and DROP omits COLUMN
ALTER TABLE events
    ADD COLUMN a int,
    ADD COLUMN b int DEFAULT 0;

ALTER TABLE events DROP legacy_payload;
