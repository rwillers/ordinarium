CREATE TABLE IF NOT EXISTS service_templates (
  id TEXT PRIMARY KEY NOT NULL,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL COLLATE NOCASE,
  rite TEXT NOT NULL,
  configuration TEXT NOT NULL,
  is_default INTEGER NOT NULL DEFAULT 0,
  UNIQUE(user_id, rite, name)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_default_service_template
  ON service_templates(user_id, rite) WHERE is_default=1;
