-- Defaults and workspace access are separate. The sole owner is parishes.owner_id.
CREATE TABLE workspace_members (
  parish_id TEXT NOT NULL REFERENCES parishes(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK(role IN ('editor','viewer')),
  status TEXT NOT NULL DEFAULT 'invited' CHECK(status IN ('invited','accepted')),
  can_approve INTEGER NOT NULL DEFAULT 0 CHECK(can_approve IN (0,1)),
  can_publish INTEGER NOT NULL DEFAULT 0 CHECK(can_publish IN (0,1)),
  can_coordinate INTEGER NOT NULL DEFAULT 0 CHECK(can_coordinate IN (0,1)),
  transfer_pending INTEGER NOT NULL DEFAULT 0 CHECK(transfer_pending IN (0,1)),
  revision INTEGER NOT NULL DEFAULT 0,
  CHECK(role='editor' OR (can_approve=0 AND can_publish=0 AND can_coordinate=0)),
  CHECK(transfer_pending=0 OR status='accepted'),
  PRIMARY KEY (parish_id, user_id)
);
CREATE INDEX idx_workspace_user ON workspace_members(user_id);
CREATE UNIQUE INDEX idx_workspace_transfer ON workspace_members(parish_id) WHERE transfer_pending=1;
