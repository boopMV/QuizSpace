
from database.catalog import CATALOG
from services.authentication import password_hash
from services.quizzes import create_quiz

ACCOUNTS = [
    ("teacher", "space2026", "Евгений Губин", "teacher"),
    ("student", "quiz2026", "Михайлов Сергей", "student"),
    ("student2", "quiz2026", "Мария Соколова", "student"),
    ("student3", "quiz2026", "Иван Кузнецов", "student"),
]


def install_catalog(db):
    if not db.execute("SELECT 1 FROM users").fetchone():
        db.executemany(
            "INSERT INTO users(login, password_hash, name, role) VALUES(?, ?, ?, ?)",
            [(login, password_hash(pw), name, role) for login, pw, name, role in ACCOUNTS],
        )
    else:
        db.executemany(
            "UPDATE quizzes SET active = 0 WHERE id = ? AND title = ? AND teacher_id = 1",
            [(1, "Основы веб-разработки"), (2, "Базы данных и SQL"), (3, "Основы Python")],
        )

    for quiz in CATALOG:
        create_quiz(db, 1, quiz)
