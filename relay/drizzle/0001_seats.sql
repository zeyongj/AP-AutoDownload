-- The legacy snapshot table is independent. Rows are created on first use.
CREATE TABLE IF NOT EXISTS scanner_seats (
  id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 4),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
  version INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0),
  counts TEXT CHECK (length(counts) <= 1024),
  updated_at INTEGER CHECK (updated_at > 0),
  CHECK ((counts IS NULL) = (updated_at IS NULL))
);
