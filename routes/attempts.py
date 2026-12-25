from services.grading import get_answers, grade, save_answers
from services.quizzes import get_questions
from services.validation import Error


def start(db, student_id, quiz_id, now):
    attempt = db.execute(
        """SELECT id FROM attempts
           WHERE student_id = ? AND quiz_id = ? AND finished IS NULL""",
        (student_id, quiz_id),
    ).fetchone()
    if attempt:
        return attempt["id"]
    quiz = db.execute("SELECT * FROM quizzes WHERE id=? AND active=1", (quiz_id,)).fetchone()
    if not quiz:
        raise Error("Тест недоступен.", 404)
    deadline = now + 60 * quiz["minutes"]
    return db.execute(
        "INSERT INTO attempts(student_id, quiz_id, started, deadline) VALUES(?, ?, ?, ?)",
        (student_id, quiz_id, now, deadline),
    ).lastrowid


def find_attempt(db, attempt_id, user, action):
    row = db.execute(
        """SELECT a.*, q.title, q.teacher_id, u.name
           FROM attempts a
           JOIN quizzes q ON q.id = a.quiz_id
           JOIN users u ON u.id = a.student_id
           WHERE a.id = ?""",
        (attempt_id,),
    ).fetchone()
    if row and row["student_id"] == user["id"]:
        return row
    if row and row["teacher_id"] == user["id"] and row["finished"] and action == "detail":
        return row
    raise Error("Попытка недоступна.", 404)


def describe(db, row, now):
    result = dict(row)
    result["remaining"] = max(0, row["deadline"] - now)
    result["questions"] = get_questions(db, row["quiz_id"], reveal=bool(row["finished"]))
    result["answers"] = get_answers(db, row["id"])
    if row["finished"]:
        earned = db.execute(
            "SELECT question_id, earned FROM answers WHERE attempt_id = ?", (row["id"],)
        )
        result["earned"] = dict(earned)
    return result


def detail(db, user, attempt_id, data, now, action):
    row = find_attempt(db, attempt_id, user, action)
    if row["finished"] or action == "detail":
        return describe(db, row, now)

    save_answers(db, row, data.get("answers", {}))
    if action == "save":
        return {"saved": True, "remaining": row["deadline"] - now}

    grade(db, row, now)
    graded = find_attempt(db, attempt_id, user, "detail")
    return describe(db, graded, now)
