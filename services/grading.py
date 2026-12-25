import json

from services.quizzes import get_questions
from services.validation import Error, normalize, valid_selection


def get_answers(db, attempt_id):
    rows = db.execute("SELECT question_id, value FROM answers WHERE attempt_id = ?", (attempt_id,))
    return {row["question_id"]: json.loads(row["value"]) for row in rows}


def validate_answer(question, value):
    if question["kind"] == "text":
        if not isinstance(value, str) or len(value) > 300:
            raise Error("Ответ должен содержать не более 300 символов.")
        return value

    if not valid_selection(value, len(question["options"])):
        raise Error("Недопустимый вариант ответа.")
    if question["kind"] == "one" and len(value) > 1:
        raise Error("Выберите только один вариант.")
    return sorted(value)


def save_answers(db, attempt, values):
    if not isinstance(values, dict):
        raise Error("Ожидались ответы на вопросы.")
    questions = {str(q["id"]): q for q in get_questions(db, attempt["quiz_id"])}
    for key, value in values.items():
        q = questions.get(key)
        if not q:
            raise Error("Вопрос не относится к этому тесту.")
        answer = validate_answer(q, value)
        db.execute(
            """INSERT INTO answers(attempt_id, question_id, value) VALUES(?, ?, ?)
               ON CONFLICT(attempt_id, question_id) DO UPDATE SET value = excluded.value""",
            (attempt["id"], q["id"], json.dumps(answer, ensure_ascii=False)),
        )


def grade(db, attempt, now):
    answers = get_answers(db, attempt["id"])
    score = 0
    for q in get_questions(db, attempt["quiz_id"], reveal=True):
        value = answers.get(q["id"])
        if value is None:
            continue
        if q["kind"] == "text":
            correct = normalize(value) == normalize(q["solution"])
        else:
            correct = value == q["solution"]
        earned = q["points"] if correct else 0
        score += earned
        db.execute(
            "UPDATE answers SET earned = ? WHERE attempt_id = ? AND question_id = ?",
            (earned, attempt["id"], q["id"]),
        )
    db.execute(
        "UPDATE attempts SET finished = ?, score = ? WHERE id = ? AND finished IS NULL",
        (min(now, attempt["deadline"]), score, attempt["id"]),
    )


def expire(db, now):
    overdue = db.execute(
        "SELECT * FROM attempts WHERE finished IS NULL AND deadline <= ?", (now,)
    ).fetchall()
    for attempt in overdue:
        grade(db, attempt, now)
