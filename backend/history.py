"""Immutable input snapshots and solve history, stored transactionally."""
import os
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def _connect():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("Database not configured")
    return psycopg.connect(dsn, connect_timeout=3, row_factory=dict_row)


def save_dataset(payload, actor=None):
    identifier = uuid4()
    with _connect() as conn:
        conn.execute("INSERT INTO scheduling_datasets(dataset_id,payload) VALUES (%s,%s)",
                     (identifier, Jsonb(payload)))
        if actor:
            conn.execute("INSERT INTO audit_events(actor,action,target) VALUES (%s,%s,%s)", (actor,'dataset.created',str(identifier)))
    return identifier


def get_dataset(identifier):
    with _connect() as conn:
        row = conn.execute("SELECT payload FROM scheduling_datasets WHERE dataset_id=%s",
                           (identifier,)).fetchone()
    return None if row is None else row["payload"]


def save_run(dataset_id, configuration, result, actor=None):
    run_id = uuid4()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO scheduling_runs(run_id,dataset_id,configuration,status,result) VALUES (%s,%s,%s,%s,%s)",
            (run_id, dataset_id, Jsonb(configuration), result["status"], Jsonb(result)))
        if actor:
            conn.execute("INSERT INTO audit_events(actor,action,target) VALUES (%s,%s,%s)", (actor,'run.created',str(run_id)))
    return run_id


def list_runs(dataset_id, limit=50):
    with _connect() as conn:
        return conn.execute(
            "SELECT run_id,dataset_id,created_at,status FROM scheduling_runs WHERE dataset_id=%s "
            "ORDER BY created_at DESC,run_id LIMIT %s", (dataset_id, limit)).fetchall()


def get_run(identifier):
    with _connect() as conn:
        return conn.execute("SELECT * FROM scheduling_runs WHERE run_id=%s", (identifier,)).fetchone()


def list_datasets(limit=100):
    with _connect() as conn:
        return conn.execute(
            "SELECT dataset_id,created_at,payload FROM scheduling_datasets "
            "ORDER BY created_at DESC,dataset_id LIMIT %s", (limit,)).fetchall()

def cached_run(dataset_id, configuration):
    """Reuse only verified automatic results, not manually modified drafts."""
    with _connect() as conn:
        return conn.execute(
            "SELECT run_id,result FROM scheduling_runs WHERE dataset_id=%s AND configuration=%s "
            "AND (status IN ('OPTIMAL','FEASIBLE') OR (status='DRAFT' AND result @> '{\"minimum_conflict\":true,\"minimum_proven\":true}'::jsonb)) AND NOT (result @> '{\"manual\":true}'::jsonb) "
            "ORDER BY created_at,run_id LIMIT 1",(dataset_id,Jsonb(configuration))).fetchone()
