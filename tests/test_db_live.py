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
