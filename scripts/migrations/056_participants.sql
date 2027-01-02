CREATE TABLE parish_roster_delegates (
  parish_id TEXT PRIMARY KEY NOT NULL REFERENCES parishes(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  grant_id TEXT NOT NULL UNIQUE,
  organization_id TEXT,
  organization_name TEXT
);
CREATE TABLE ministry_plans (
  service_id INTEGER PRIMARY KEY REFERENCES services(id) ON DELETE CASCADE,
  grant_id TEXT NOT NULL REFERENCES parish_roster_delegates(grant_id) ON DELETE CASCADE,
  plan_id TEXT NOT NULL,
  service_type_id TEXT NOT NULL,
  plan_name TEXT NOT NULL,
  checked_at TEXT
);
CREATE TABLE ministry_roster_links (
  assignment_id TEXT PRIMARY KEY NOT NULL REFERENCES ministry_assignments(id) ON DELETE CASCADE,
  service_id INTEGER NOT NULL REFERENCES ministry_plans(service_id) ON DELETE CASCADE,
  team_member_id TEXT NOT NULL,
  UNIQUE(service_id,team_member_id)
);

CREATE TRIGGER retire_parish_delegates_member AFTER DELETE ON workspace_members
WHEN OLD.status='accepted' AND NOT EXISTS(SELECT 1 FROM parishes WHERE id=OLD.parish_id AND owner_id=OLD.user_id)
BEGIN
  DELETE FROM parish_roster_delegates WHERE user_id=OLD.user_id AND parish_id=OLD.parish_id;
END;

CREATE TRIGGER retire_parish_delegates_owner AFTER UPDATE OF owner_id ON parishes
WHEN OLD.owner_id<>NEW.owner_id
BEGIN
  DELETE FROM parish_roster_delegates WHERE user_id=OLD.owner_id AND parish_id=OLD.id;
END;
