import time

from routes.attempts import detail, start
from services.analytics import dashboard
from services.grading import expire
from services.quizzes import create_quiz, delete_quiz
from services.validation import Error, number


def dispatch(db, user, action, data):
    now = time.time()
    expire(db, now)

    if action == "home":
        return dashboard(db, user)
    if action in ("create", "archive", "delete") and user["role"] != "teacher":
        raise Error("Управлять тестами может только преподаватель.", 403)
    if action == "create":
        return {"id": create_quiz(db, user["id"], data)}

    item_id = number(data.get("id"), 2**53 - 1, "Номер записи")
    if action == "archive":
        return toggle_archive(db, user["id"], item_id)
    if action == "delete":
        delete_quiz(db, user["id"], item_id, data.get("title"))
        return {"ok": True}
    if action == "start" and user["role"] == "student":
        attempt_id = start(db, user["id"], item_id, now)
        return detail(db, user, attempt_id, {}, now, "detail")
    if action in ("detail", "save", "finish"):
        return detail(db, user, item_id, data, now, action)
    raise Error("Недостаточно прав для этого действия.", 403)


def toggle_archive(db, teacher_id, quiz_id):
    changed = db.execute(
        "UPDATE quizzes SET active = 1 - active WHERE id = ? AND teacher_id = ?",
        (quiz_id, teacher_id),
    )
    if not changed.rowcount:
        raise Error("Тест не найден.", 404)
    return {"ok": True}
