import hashlib
import hmac
import secrets

from services.validation import Error


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return salt + ":" + digest.hex()


def authenticate(db, login, password):
    if not isinstance(login, str) or not isinstance(password, str) or len(password) > 200:
        raise Error("Проверьте логин и пароль.", 401)
    row = db.execute("SELECT * FROM users WHERE login=?", (login.strip().lower(),)).fetchone()
    if row:
        stored = row["password_hash"]
        if hmac.compare_digest(stored, password_hash(password, stored.split(":")[0])):
            return row["id"]
    raise Error("Неверный логин или пароль.", 401)
