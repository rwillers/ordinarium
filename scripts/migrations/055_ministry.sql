CREATE TABLE ministry_assignments (
  id TEXT PRIMARY KEY NOT NULL,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  ministry TEXT NOT NULL CHECK (ministry IN ('clergy','reader','musician')),
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK (status IN ('invited','accepted','declined','vacant')),
  position TEXT NOT NULL,
  invited_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(service_id,ministry,user_id)
);
CREATE INDEX idx_ministry_user ON ministry_assignments(user_id,status);

CREATE TABLE ministry_notes (
  id TEXT PRIMARY KEY NOT NULL,
  assignment_id TEXT NOT NULL REFERENCES ministry_assignments(id) ON DELETE CASCADE,
  occurrence_key TEXT NOT NULL,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_ministry_notes ON ministry_notes(assignment_id);

CREATE TRIGGER retire_parish_assignments_member AFTER DELETE ON workspace_members
WHEN OLD.status='accepted' AND NOT EXISTS(SELECT 1 FROM parishes WHERE id=OLD.parish_id AND owner_id=OLD.user_id)
BEGIN
  DELETE FROM ministry_assignments WHERE user_id=OLD.user_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON s.user_id=w.resource_id
    WHERE w.parish_id=OLD.parish_id
  );
END;

CREATE TRIGGER retire_parish_assignments_owner AFTER UPDATE OF owner_id ON parishes
WHEN OLD.owner_id<>NEW.owner_id
BEGIN
  DELETE FROM ministry_assignments WHERE user_id=OLD.owner_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON s.user_id=w.resource_id
    WHERE w.parish_id=OLD.id
  );
END;
