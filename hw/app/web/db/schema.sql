CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('submitter', 'reviewer', 'admin')),
  unit TEXT CHECK (unit IN ('U1', 'U2') OR unit IS NULL),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS batches (
  id BIGSERIAL PRIMARY KEY,
  created_by BIGINT NOT NULL REFERENCES users(id),
  unit TEXT NOT NULL CHECK (unit IN ('U1', 'U2')),
  urgent BOOLEAN NOT NULL DEFAULT false,
  item_count INTEGER NOT NULL CHECK (item_count BETWEEN 1 AND 30),
  received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS items (
  id BIGSERIAL PRIMARY KEY,
  batch_id BIGINT NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
  unit TEXT NOT NULL CHECK (unit IN ('U1', 'U2')),
  urgent BOOLEAN NOT NULL DEFAULT false,
  item_no INTEGER NOT NULL CHECK (item_no BETWEEN 1 AND 30),
  text TEXT NOT NULL,
  char_len INTEGER NOT NULL CHECK (char_len >= 0),
  status TEXT NOT NULL CHECK (status IN ('QUEUED', 'PROCESSING', 'OK', 'WARN', 'ALERT', 'INVALID', 'ERROR')),
  original_status TEXT CHECK (original_status IN ('OK', 'WARN', 'ALERT', 'INVALID', 'ERROR')),
  attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
  seq BIGINT,
  picked_at TIMESTAMPTZ,
  next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  label TEXT,
  conf_pct INTEGER CHECK (conf_pct BETWEEN 0 AND 100),
  raw JSONB,
  x_upstream TEXT,
  request_id TEXT,
  last_error TEXT,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ,
  UNIQUE(batch_id, item_no)
);

CREATE INDEX IF NOT EXISTS idx_items_queue ON items (status, urgent, id) WHERE status = 'QUEUED';
CREATE INDEX IF NOT EXISTS idx_items_pending_normal ON items (urgent, status) WHERE status IN ('QUEUED', 'PROCESSING');
CREATE INDEX IF NOT EXISTS idx_items_unit_day ON items (unit, received_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_retry ON items (seq) WHERE status = 'QUEUED' AND seq IS NOT NULL;

CREATE TABLE IF NOT EXISTS overrides (
  id BIGSERIAL PRIMARY KEY,
  item_id BIGINT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  from_status TEXT NOT NULL CHECK (from_status IN ('OK', 'WARN', 'ALERT', 'INVALID', 'ERROR')),
  to_status TEXT NOT NULL CHECK (to_status IN ('OK', 'WARN', 'ALERT', 'INVALID')),
  reason TEXT NOT NULL,
  by_user BIGINT NOT NULL REFERENCES users(id),
  at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ai_calls (
  id BIGSERIAL PRIMARY KEY,
  item_id BIGINT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  attempt INTEGER NOT NULL CHECK (attempt BETWEEN 1 AND 3),
  epoch BIGINT NOT NULL,
  request_id TEXT,
  x_upstream TEXT,
  http_status INTEGER NOT NULL DEFAULT 0,
  t_send TIMESTAMPTZ NOT NULL,
  t_recv TIMESTAMPTZ NOT NULL,
  ok BOOLEAN NOT NULL,
  error TEXT
);

CREATE INDEX IF NOT EXISTS idx_ai_calls_item ON ai_calls (item_id, attempt);

CREATE TABLE IF NOT EXISTS upstream_stats (
  upstream TEXT PRIMARY KEY,
  response_count BIGINT NOT NULL DEFAULT 0,
  last_result TEXT NOT NULL CHECK (last_result IN ('ok', 'fail')),
  last_response_at TIMESTAMPTZ,
  last_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dispatcher_state (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  paused BOOLEAN NOT NULL DEFAULT false,
  seq_counter BIGINT NOT NULL DEFAULT 0,
  urgent_streak INTEGER NOT NULL DEFAULT 0,
  epoch BIGINT NOT NULL DEFAULT 0
);

INSERT INTO dispatcher_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING;
