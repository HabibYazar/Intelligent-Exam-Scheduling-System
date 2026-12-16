import os
import unittest
from pathlib import Path
from unittest.mock import patch
import psycopg
from backend.db import check_database


@unittest.skipUnless(os.environ.get("IESS_TEST_DATABASE"), "Requires disposable CI PostgreSQL")
class LiveDatabaseTests(unittest.TestCase):
    def test_initialize_schema_and_identity_constraints(self):
        dsn = os.environ["IESS_TEST_DATABASE"]
        with psycopg.connect(dsn) as conn:
            for file in ("schema.sql", "resources.sql", "history.sql"):
                conn.execute((Path(__file__).resolve().parents[1] / "database" / file).read_text())
            conn.execute("INSERT INTO persons VALUES (%s)", ("P1",))
            conn.execute("INSERT INTO student_registrations VALUES (%s, %s, %s)", ("A", "P1", "SE"))
            conn.execute("INSERT INTO student_registrations VALUES (%s, %s, %s)", ("B", "P1", "IE"))
            self.assertEqual(conn.execute("SELECT count(DISTINCT person_id) FROM student_registrations").fetchone()[0], 1)
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                with conn.transaction():
                    conn.execute("INSERT INTO student_registrations VALUES (%s, %s, %s)", ("C", "UNKNOWN", "IE"))
        with patch.dict(os.environ, {"DATABASE_URL": dsn}):
            self.assertEqual(check_database(), "ready")

    def test_persistent_history(self):
        from backend import history
        dsn = os.environ["IESS_TEST_DATABASE"]
        with psycopg.connect(dsn) as conn:
            conn.execute((Path(__file__).resolve().parents[1] / "database" / "history.sql").read_text())
        with patch.dict(os.environ, {"DATABASE_URL": dsn}):
            dataset = history.save_dataset({"example": True})
            self.assertEqual(history.get_dataset(dataset), {"example": True})
            run = history.save_run(dataset, {"daily_limit": 2},
                                   {"status": "INFEASIBLE", "starts": {}})
            self.assertEqual(history.get_run(run)["status"], "INFEASIBLE")
            self.assertEqual(history.list_runs(dataset)[0]["run_id"], run)


    def test_auth_sessions_and_single_publication(self):
        from backend import auth, history, publication
        dsn = os.environ["IESS_TEST_DATABASE"]
        with psycopg.connect(dsn) as conn:
            for name in ("history.sql","access.sql","hardening.sql"):
                conn.execute((Path(__file__).resolve().parents[1] / "database" / name).read_text())
            conn.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s)",
                         ("ci-student",auth.password_hash("a-long-test-password"),"student","P1"))
        with patch.dict(os.environ, {"DATABASE_URL":dsn}):
            self.assertIsNone(auth.login("ci-student","wrong"))
            session = auth.login("ci-student","a-long-test-password")
            self.assertEqual(auth.get_account(session["token"])["person_id"],"P1")
            auth.revoke(session["token"])
            self.assertIsNone(auth.get_account(session["token"]))
            d1, d2 = history.save_dataset({"registrations":[]}),history.save_dataset({"registrations":[]})
            r1 = history.save_run(d1,{},{"status":"OPTIMAL"})
            r2 = history.save_run(d2,{},{"status":"OPTIMAL"})
            publication.publish(d1,r1)
            publication.publish(d2,r2)
            with history._connect() as conn:
                self.assertEqual(conn.execute("SELECT run_id FROM published_runs").fetchall(),[{"run_id":r2}])


    def test_login_limit_and_audit_deletion(self):
        from backend import security, history, publication
        dsn = os.environ["IESS_TEST_DATABASE"]
        with psycopg.connect(dsn) as conn:
            for name in ("history.sql","access.sql","hardening.sql"):
                conn.execute((Path(__file__).resolve().parents[1] / "database" / name).read_text())
        with patch.dict(os.environ, {"DATABASE_URL":dsn}):
            for _ in range(8):
                security.reserve_login("ci-limited")
            with self.assertRaises(security.LoginLimited):
                security.reserve_login("CI-LIMITED")
            inactive = history.save_dataset({"registrations":[]},"ci-admin")
            run = history.save_run(inactive,{},{"status":"INFEASIBLE"},"ci-admin")
            self.assertEqual(security.delete_inactive_dataset(inactive,"ci-admin"),"deleted")
            self.assertIsNone(history.get_dataset(inactive))
            self.assertIsNone(history.get_run(run))
            active = history.save_dataset({"registrations":[]},"ci-admin")
            active_run = history.save_run(active,{},{"status":"OPTIMAL"},"ci-admin")
            publication.publish(active,active_run,"ci-admin")
            self.assertEqual(security.delete_inactive_dataset(active,"ci-admin"),"published")
            actions = {row["action"] for row in security.recent_events()}
            self.assertTrue({"dataset.created","run.created","run.published","dataset.deleted"} <= actions)

    def test_cached_automatic_only(self):
        from backend import history
        dsn=os.environ["IESS_TEST_DATABASE"]
        with psycopg.connect(dsn) as conn:
            conn.execute((Path(__file__).resolve().parents[1]/"database"/"history.sql").read_text())
        with patch.dict(os.environ,{"DATABASE_URL":dsn}):
            dataset=history.save_dataset({"cache_test":True})
            config={"daily_limit":2}
            history.save_run(dataset,config,{"status":"FEASIBLE","manual":True})
            self.assertIsNone(history.cached_run(dataset,config))
            run=history.save_run(dataset,config,{"status":"FEASIBLE"})
            self.assertEqual(history.cached_run(dataset,config)["run_id"],run)
            self.assertIsNone(history.cached_run(dataset,{"daily_limit":3}))
