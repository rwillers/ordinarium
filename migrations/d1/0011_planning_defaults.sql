ALTER TABLE services ADD COLUMN planning_metadata TEXT CHECK (planning_metadata IS NULL OR json_valid(planning_metadata));

CREATE TABLE planning_library (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  data TEXT NOT NULL,
  PRIMARY KEY (user_id, kind, key)
);

CREATE TABLE parishes (
  id TEXT PRIMARY KEY NOT NULL,
  owner_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL,
  zone TEXT NOT NULL
);

CREATE TABLE parish_memberships (
  parish_id TEXT NOT NULL REFERENCES parishes(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK (status IN ('invited', 'active', 'inactive')),
  PRIMARY KEY (parish_id, user_id)
);
CREATE UNIQUE INDEX idx_active_parish ON parish_memberships(user_id) WHERE status='active';

CREATE TABLE parish_templates (
  id TEXT PRIMARY KEY NOT NULL,
  parish_id TEXT NOT NULL REFERENCES parishes(id) ON DELETE CASCADE,
  rite TEXT NOT NULL,
  name TEXT NOT NULL,
  configuration TEXT NOT NULL CHECK (json_valid(configuration)),
  UNIQUE (parish_id, rite)
);
