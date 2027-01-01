CREATE TABLE service_editions (
  id TEXT PRIMARY KEY NOT NULL,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  payload TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_service_editions_service ON service_editions(service_id);

-- Keep managed URLs outside service_shares. Older versions serving that
-- table cannot mistake fixed or protected content for a public live link.
CREATE TABLE service_links (
  id TEXT PRIMARY KEY NOT NULL,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  share_uuid TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  edition_id TEXT REFERENCES service_editions(id) ON DELETE CASCADE,
  default_live INTEGER NOT NULL DEFAULT 0,
  revoked_at TEXT,
  expires_at TEXT,
  password_hash TEXT,
  generation INTEGER NOT NULL DEFAULT 0,
  attempt_window INTEGER NOT NULL DEFAULT 0,
  attempts INTEGER NOT NULL DEFAULT 0,
  label TEXT NOT NULL DEFAULT '',
  request_id TEXT,
  UNIQUE(service_id, request_id)
);
CREATE UNIQUE INDEX idx_default_live ON service_links(service_id)
  WHERE default_live=1 AND revoked_at IS NULL;
CREATE INDEX idx_share_edition ON service_links(edition_id);

CREATE TABLE service_live_updates (
  service_id INTEGER PRIMARY KEY REFERENCES services(id) ON DELETE CASCADE,
  digest TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
