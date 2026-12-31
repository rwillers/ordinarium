ALTER TABLE services ADD COLUMN revision INTEGER NOT NULL DEFAULT 0;

CREATE TABLE service_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  service_id INTEGER NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('undo','redo','named','deleted')),
  label TEXT NOT NULL,
  snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_service_history_owner ON service_history(user_id,service_id,kind,id);
CREATE INDEX idx_service_history_deleted ON service_history(kind,created_at);

CREATE TRIGGER service_history_limit AFTER INSERT ON service_history
WHEN NEW.kind='undo'
BEGIN
  DELETE FROM service_history WHERE id IN (
    SELECT id FROM service_history WHERE user_id=NEW.user_id AND service_id=NEW.service_id
    AND kind='undo' ORDER BY id DESC LIMIT -1 OFFSET 50
  );
END;
