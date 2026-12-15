"""Database-backed fixed-window login limits and metadata-only audit records."""
import hashlib
from backend.history import _connect


class LoginLimited(Exception):
    pass


def reserve_login(username):
    # A shared global bucket also limits attempts against nonexistent usernames.
    keys = [("global", 120), ("account:"+username.casefold(), 8)]
    with _connect() as conn:
        conn.execute("DELETE FROM login_limits WHERE expires_at <= now()")
        for key, maximum in keys:
            digest = hashlib.sha256(key.encode()).hexdigest()
            row = conn.execute(
                "INSERT INTO login_limits VALUES (%s,1,now()+interval '15 minutes') "
                "ON CONFLICT(key_hash) DO UPDATE SET attempts=login_limits.attempts+1 "
                "RETURNING attempts", (digest,)).fetchone()
            if row["attempts"] > maximum:
                raise LoginLimited()


def record(actor, action, target=""):
    with _connect() as conn:
        conn.execute("INSERT INTO audit_events(actor,action,target) VALUES (%s,%s,%s)",
                     (actor,action,target))


def recent_events(limit=100):
    with _connect() as conn:
        return conn.execute("SELECT event_id,created_at,actor,action,target FROM audit_events "
                            "ORDER BY event_id DESC LIMIT %s",(limit,)).fetchall()


def delete_inactive_dataset(dataset_id, actor):
    """Delete an inactive snapshot and dependent runs atomically; never active publication."""
    with _connect() as conn:
        conn.execute("LOCK TABLE published_runs IN EXCLUSIVE MODE")
        row = conn.execute("SELECT dataset_id FROM scheduling_datasets WHERE dataset_id=%s FOR UPDATE",
                           (dataset_id,)).fetchone()
        if not row:
            return "missing"
        if conn.execute("SELECT 1 FROM published_runs WHERE dataset_id=%s",(dataset_id,)).fetchone():
            return "published"
        conn.execute("DELETE FROM scheduling_runs WHERE dataset_id=%s",(dataset_id,))
        conn.execute("DELETE FROM scheduling_datasets WHERE dataset_id=%s",(dataset_id,))
        conn.execute("INSERT INTO audit_events(actor,action,target) VALUES (%s,%s,%s)",
                     (actor,"dataset.deleted",str(dataset_id)))
        return "deleted"
