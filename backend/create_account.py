"""Provision accounts locally; no default credentials or public registration."""
import argparse
from getpass import getpass
from backend.auth import password_hash
from backend.history import _connect


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("role", choices=["admin", "student"])
    parser.add_argument("--person-id")
    args = parser.parse_args()
    if not args.username.strip() or (args.role == "student") != bool(args.person_id):
        parser.error("Student accounts require a canonical person ID; admins do not")
    password = getpass("Password (at least 12 characters): ")
    if len(password) < 12 or len(password) > 256 or password != getpass("Repeat password: "):
        parser.error("Invalid or mismatched password")
    with _connect() as conn:
        conn.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s)",
                     (args.username, password_hash(password), args.role, args.person_id))
    print("Account created")


if __name__ == "__main__":
    main()
