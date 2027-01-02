ALTER TABLE service_history ADD COLUMN actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL;

CREATE TABLE service_reviewers (
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  invited_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(service_id,user_id)
);
CREATE TABLE service_threads (
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  occurrence TEXT NOT NULL,
  title TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolved_at TEXT,
  resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  PRIMARY KEY(service_id,occurrence)
);
CREATE TABLE service_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  service_id INTEGER NOT NULL,
  occurrence TEXT NOT NULL,
  author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  body TEXT NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 4000),
  mention_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  request_id TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(service_id,occurrence) REFERENCES service_threads(service_id,occurrence) ON DELETE CASCADE
);
CREATE INDEX idx_service_comments_thread ON service_comments(service_id,occurrence,id);
CREATE TABLE team_alerts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK(kind IN ('mention','reply','review','approval')),
  occurrence TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_team_alerts_recipient ON team_alerts(user_id,id);

-- A later invitation cannot inherit a previous service assignment or inbox.
CREATE TRIGGER clear_service_reviewers AFTER DELETE ON workspace_members
BEGIN
  DELETE FROM service_reviewers WHERE user_id=OLD.user_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON w.resource_id=s.user_id WHERE w.parish_id=OLD.parish_id
  );
  -- During transfer the incoming owner loses the membership row, not access.
  DELETE FROM team_alerts WHERE user_id=OLD.user_id
    AND NOT EXISTS (SELECT 1 FROM parishes WHERE id=OLD.parish_id AND owner_id=OLD.user_id)
    AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON w.resource_id=s.user_id WHERE w.parish_id=OLD.parish_id
  );
END;

CREATE TRIGGER clear_service_reviewers_notice AFTER DELETE ON service_reviewers
BEGIN
  DELETE FROM team_alerts WHERE user_id=OLD.user_id AND service_id=OLD.service_id AND kind='review';
END;

-- Explicit reviewer permission belongs to a viewer's current role assignment.
CREATE TRIGGER clear_service_reviewers_role AFTER UPDATE OF role ON workspace_members
WHEN OLD.role<>NEW.role
BEGIN
  DELETE FROM service_reviewers WHERE user_id=OLD.user_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON w.resource_id=s.user_id WHERE w.parish_id=OLD.parish_id
  );
END;

-- The outgoing owner never had a membership row to delete.
CREATE TRIGGER clear_service_reviewers_owner AFTER UPDATE OF owner_id ON parishes
WHEN OLD.owner_id<>NEW.owner_id
BEGIN
  DELETE FROM service_reviewers WHERE user_id=OLD.owner_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON w.resource_id=s.user_id WHERE w.parish_id=OLD.id
  );
  DELETE FROM team_alerts WHERE user_id=OLD.owner_id AND service_id IN (
    SELECT s.id FROM services s JOIN workspace_resources w ON w.resource_id=s.user_id WHERE w.parish_id=OLD.id
  );
END;
