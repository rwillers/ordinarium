CREATE TABLE service_music (
  id TEXT PRIMARY KEY NOT NULL,
  service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
  occurrence_key TEXT NOT NULL,
  placement TEXT NOT NULL CHECK (placement IN ('before','after')),
  title TEXT NOT NULL,
  number TEXT NOT NULL,
  tune TEXT NOT NULL,
  credit TEXT NOT NULL,
  bulletin INTEGER NOT NULL DEFAULT 0,
  musician INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_service_music ON service_music(service_id,occurrence_key);
CREATE TABLE rehearsal_cues (
  music_id TEXT NOT NULL REFERENCES service_music(id) ON DELETE CASCADE,
  assignment_id TEXT NOT NULL REFERENCES ministry_assignments(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  PRIMARY KEY (music_id,assignment_id,author_id)
);
