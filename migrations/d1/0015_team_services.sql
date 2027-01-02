-- Each shared plan has its own non-login storage identity. This keeps all
-- existing owner-qualified joins and foreign keys independent of membership.
CREATE TABLE workspace_resources (
  resource_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT CHECK(resource_id<0),
  parish_id TEXT NOT NULL REFERENCES parishes(id) ON DELETE RESTRICT
);
CREATE INDEX workspace_plans ON workspace_resources(parish_id);
CREATE TABLE workspace_library (
  id TEXT PRIMARY KEY NOT NULL,
  parish_id TEXT NOT NULL REFERENCES parishes(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK(kind IN ('template','element','wording')),
  name TEXT NOT NULL,
  content TEXT NOT NULL CHECK(json_valid(content)),
  UNIQUE(parish_id,kind,name)
);
