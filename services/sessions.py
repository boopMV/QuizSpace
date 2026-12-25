import secrets
import time

from services.authentication import authenticate
from services.validation import Error

sessions = {}


def identify(db, action, data, token):
    now = time.time()
    for key, (_, until) in list(sessions.items()):
        if until <= now:
            sessions.pop(key, None)

    if action == "logout":
        sessions.pop(token, None)
        return None, ""

    cookie = None
    if action == "login":
        uid = authenticate(db, data.get("login"), data.get("password"))
        sessions.pop(token, None)
        cookie = secrets.token_urlsafe(32)
        sessions[cookie] = (uid, now + 43200)
    else:
        uid = sessions.get(token, (None,))[0]
    if not uid:
        raise Error("Войдите в QuizSpace.", 401)
    user = db.execute("SELECT id, name, role FROM users WHERE id = ?", (uid,)).fetchone()
    return user, cookie
