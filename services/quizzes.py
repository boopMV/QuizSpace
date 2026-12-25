from services.validation import Error, clean, normalize, number, valid_selection

SUBJECTS = {
    "hardware": "Архитектура ПК",
    "algorithm": "Алгоритмы",
    "network": "Компьютерные сети",
    "quality": "Тестирование ПО",
    "general": "Другие дисциплины",
}


def create_quiz(db, teacher_id, data):
    title = clean(data.get("title"), 100, "Название теста")
    minutes = number(data.get("minutes"), 180, "Время в минутах")
    theme = data.get("theme", "general")
    if not isinstance(theme, str) or theme not in SUBJECTS:
        raise Error("Выберите дисциплину.")
    questions = data.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 50:
        raise Error("Добавьте от 1 до 50 вопросов.")
    quiz_id = db.execute(
        "INSERT INTO quizzes(teacher_id,title,minutes,theme) VALUES(?,?,?,?)",
        (teacher_id, title, minutes, theme)
    ).lastrowid
    for i, q in enumerate(questions, 1):
        add_question(db, quiz_id, i, q)
    return quiz_id


def delete_quiz(db, teacher_id, quiz_id, expected_title=None):
    quiz = db.execute(
        "SELECT title FROM quizzes WHERE id = ? AND teacher_id = ?",
        (quiz_id, teacher_id),
    ).fetchone()
    if not quiz:
        raise Error("Тест не найден.", 404)
    if expected_title is not None and quiz["title"] != expected_title:
        raise Error("Список тестов изменился. Обновите страницу.", 409)
    pending = db.execute(
        "SELECT 1 FROM attempts WHERE quiz_id = ? AND finished IS NULL LIMIT 1",
        (quiz_id,),
    ).fetchone()
    if pending:
        raise Error("Этот тест ещё проходят. Дождитесь окончания всех попыток.", 409)

    db.execute(
        "DELETE FROM answers WHERE attempt_id IN (SELECT id FROM attempts WHERE quiz_id = ?)",
        (quiz_id,),
    )
    db.execute("DELETE FROM attempts WHERE quiz_id = ?", (quiz_id,))
    db.execute(
        "DELETE FROM options WHERE question_id IN (SELECT id FROM questions WHERE quiz_id = ?)",
        (quiz_id,),
    )
    db.execute("DELETE FROM questions WHERE quiz_id = ?", (quiz_id,))
    db.execute("DELETE FROM quizzes WHERE id = ? AND teacher_id = ?", (quiz_id, teacher_id))


def add_question(db, quiz_id, i, q):
    if not isinstance(q, dict) or q.get("kind") not in ("one", "many", "text"):
        raise Error(f"Выберите тип вопроса №{i}.")
    prompt = clean(q.get("prompt"), 600, f"Вопрос №{i}")
    points = number(q.get("points"), 100, f"Баллы за вопрос №{i}")
    kind = q["kind"]
    solution = clean(q.get("solution"), 300, "Правильный ответ") if kind == "text" else None
    qid = db.execute(
        "INSERT INTO questions(quiz_id,prompt,kind,points,solution) VALUES(?,?,?,?,?)",
        (quiz_id, prompt, kind, points, solution)
    ).lastrowid
    if kind != "text":
        add_options(db, qid, i, kind, q)


def add_options(db, qid, i, kind, q):
    options, correct = q.get("options"), q.get("correct")

    if not isinstance(options, list) or not 2 <= len(options) <= 8:
        raise Error(f"Вопрос №{i} должен содержать от 2 до 8 вариантов.")
    options = [clean(o, 300, "Вариант ответа") for o in options]
    if len(set(map(normalize, options))) != len(options):
        raise Error(f"В вопросе №{i} повторяются варианты.")
    if not valid_selection(correct, len(options)):
        raise Error(f"В вопросе №{i} некорректно указаны правильные варианты.")
    if kind == "one" and len(correct) != 1:
        raise Error(f"Вопрос №{i}. Отметьте один правильный ответ.")
    if kind == "many" and len(correct) < 2:
        raise Error(f"Вопрос №{i}. Отметьте не менее двух правильных ответов.")
    db.executemany(
        "INSERT INTO options(question_id, label, correct) VALUES(?, ?, ?)",
        [(qid, label, index in correct) for index, label in enumerate(options)],
    )


def get_questions(db, quiz_id, reveal=False):
    items = []
    for row in db.execute("SELECT * FROM questions WHERE quiz_id=? ORDER BY id", (quiz_id,)):
        q = dict(row)
        solution = q.pop("solution")
        options = db.execute("SELECT * FROM options WHERE question_id=? ORDER BY id", (q["id"],)).fetchall()
        q["options"] = [o["label"] for o in options]
        if reveal:
            q["solution"] = solution if q["kind"] == "text" else [
                i for i, o in enumerate(options) if o["correct"]]
        items.append(q)
    return items
