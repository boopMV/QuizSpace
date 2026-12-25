from services.quizzes import SUBJECTS


def visible_quizzes(db, user):
    rows = db.execute(
        """
        SELECT q.*, COUNT(p.id) AS count, SUM(p.points) AS total, a.id AS pending
        FROM quizzes q
        JOIN questions p ON p.quiz_id = q.id
        LEFT JOIN attempts a ON a.quiz_id = q.id AND a.student_id = :id AND a.finished IS NULL
        WHERE (:role = 'teacher' AND q.teacher_id = :id)
           OR (:role = 'student' AND (q.active = 1 OR a.id IS NOT NULL))
        GROUP BY q.id
        ORDER BY q.active DESC, q.id DESC
        """,
        dict(user),
    )
    return [dict(row) for row in rows]


def finished_attempts(db, user):
    rows = db.execute(
        """
        SELECT a.id, a.quiz_id, a.student_id, a.finished, a.score, u.name,
               q.title, q.theme, q.active,
               (SELECT SUM(points) FROM questions WHERE quiz_id = q.id) AS total
        FROM attempts a
        JOIN quizzes q ON q.id = a.quiz_id
        JOIN users u ON u.id = a.student_id
        WHERE a.finished IS NOT NULL
          AND ((:role = 'teacher' AND q.teacher_id = :id)
            OR (:role = 'student' AND a.student_id = :id))
        ORDER BY a.finished DESC
        """,
        dict(user),
    )
    return [dict(row) for row in rows]


def dashboard(db, user):
    return {
        "user": dict(user),
        "subjects": SUBJECTS,
        "quizzes": visible_quizzes(db, user),
        "results": finished_attempts(db, user),
    }
