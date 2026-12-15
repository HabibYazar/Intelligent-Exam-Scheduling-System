CREATE TABLE IF NOT EXISTS scheduling_datasets (
    dataset_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object')
);
CREATE TABLE IF NOT EXISTS scheduling_runs (
    run_id UUID PRIMARY KEY,
    dataset_id UUID NOT NULL REFERENCES scheduling_datasets(dataset_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    configuration JSONB NOT NULL,
    status TEXT NOT NULL,
    result JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS scheduling_runs_dataset_idx
    ON scheduling_runs(dataset_id, created_at DESC);
