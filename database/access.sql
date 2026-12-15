CREATE TABLE IF NOT EXISTS accounts (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin','student')),
    person_id TEXT,
    CHECK ((role='student' AND person_id IS NOT NULL AND person_id <> '') OR
           (role='admin' AND person_id IS NULL))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    username TEXT NOT NULL REFERENCES accounts(username) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS published_runs (
    dataset_id UUID PRIMARY KEY REFERENCES scheduling_datasets(dataset_id),
    run_id UUID UNIQUE NOT NULL REFERENCES scheduling_runs(run_id),
    published_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
