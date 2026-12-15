"""Local account authentication. Session secrets are never stored in plaintext."""
import hashlib
import hmac
import secrets
from fastapi import HTTPException, Request
from backend.history import _connect


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, encoded):
    try:
        salt, digest = encoded.split(":")
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(candidate, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def login(username, password):
    from backend.security import reserve_login
    reserve_login(username)
    with _connect() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE username=%s", (username,)).fetchone()
        # Perform comparable password hashing for unknown usernames.
        encoded = row["password_hash"] if row else "00"*16 + ":" + "00"*64
        valid = verify_password(password, encoded)
        if not row or not valid:
            return None
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM sessions WHERE expires_at <= now()")
        conn.execute("INSERT INTO sessions VALUES (%s,%s,now()+interval '8 hours')",
                     (token_hash(token), username))
        return {"token": token, "role": row["role"], "username": username}


def get_account(token):
    with _connect() as conn:
        return conn.execute(
            "SELECT a.username,a.role,a.person_id FROM sessions s JOIN accounts a USING(username) "
            "WHERE s.token_hash=%s AND s.expires_at>now()", (token_hash(token),)).fetchone()


def revoke(token):
    with _connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash=%s", (token_hash(token),))


def bearer(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token or len(token)>128:
        raise HTTPException(401, "Authentication required")
    return token


def require_access(request: Request):
    import psycopg
    path = request.url.path
    if (path in ("/health", "/health/db") and request.method == "GET") or (path == "/api/v1/auth/login" and request.method == "POST"):
        return None
    try:
        account = get_account(bearer(request))
    except (psycopg.Error, RuntimeError) as exc:
        raise HTTPException(503, "Authentication service unavailable") from exc
    if account is None:
        raise HTTPException(401, "Invalid or expired session")
    if path not in ("/api/v1/auth/logout", "/api/v1/auth/me", "/api/v1/student/schedules") and account["role"] != "admin":
        raise HTTPException(403, "Administrator access required")
    return account
