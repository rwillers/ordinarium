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
