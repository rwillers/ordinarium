CREATE TABLE service_approvals (
  submission_order INTEGER PRIMARY KEY AUTOINCREMENT,
  edition_id TEXT UNIQUE NOT NULL REFERENCES service_editions(id) ON DELETE CASCADE,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  revision INTEGER NOT NULL,
  audience TEXT NOT NULL,
  stamp TEXT NOT NULL,
  selected TEXT NOT NULL CHECK(json_valid(selected)),
  submitted_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  approved_at TEXT,
  self_approved INTEGER NOT NULL DEFAULT 0,
  UNIQUE(service_id,stamp)
);
CREATE TABLE service_publications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  edition_id TEXT NOT NULL REFERENCES service_approvals(edition_id) ON DELETE CASCADE,
  link_id TEXT NOT NULL REFERENCES service_links(id) ON DELETE CASCADE,
  published_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(edition_id,link_id)
);
ALTER TABLE service_links ADD COLUMN advancing_audience TEXT;
CREATE UNIQUE INDEX idx_advancing_audience ON service_links(service_id,advancing_audience)
  WHERE revoked_at IS NULL AND advancing_audience IS NOT NULL;
