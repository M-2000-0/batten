-- safe: nullable column, no default, concurrent index build
ALTER TABLE events ADD COLUMN source text;

CREATE INDEX CONCURRENTLY idx_events_source ON events (source);
