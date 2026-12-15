"""PostgreSQL connectivity for local deployments."""
import os
import psycopg


def check_database():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        return "not_configured"
    try:
        with psycopg.connect(dsn, connect_timeout=3) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1 FROM persons LIMIT 1")
        return "ready"
    except psycopg.Error:
        return "unavailable"
