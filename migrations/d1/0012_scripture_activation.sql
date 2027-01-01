-- No passage, user data or credential is persisted.
CREATE TABLE IF NOT EXISTS scripture_activation (
  source TEXT PRIMARY KEY NOT NULL CHECK (source = 'ESV'),
  verified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
