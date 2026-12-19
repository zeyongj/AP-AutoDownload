-- Keep the original four seats and all legacy data in place.
CREATE TABLE added_scanners (
  id INTEGER PRIMARY KEY CHECK (id BETWEEN 5 AND 100),
  verifier TEXT NOT NULL UNIQUE CHECK (length(verifier) = 64),
  wrapped TEXT NOT NULL CHECK (length(wrapped) = 208),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
  version INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0),
  counts TEXT CHECK (length(counts) <= 1024),
  updated_at INTEGER CHECK (updated_at > 0),
  CHECK ((counts IS NULL) = (updated_at IS NULL))
);
