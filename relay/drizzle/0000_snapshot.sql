CREATE TABLE snapshot (
  id INTEGER PRIMARY KEY CHECK (id IN (1, 2)),
  counts TEXT NOT NULL CHECK (length(counts) <= 1024),
  updated_at INTEGER NOT NULL CHECK (updated_at > 0)
);
