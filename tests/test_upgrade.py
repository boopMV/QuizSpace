import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import connection as db
from database.catalog import CATALOG
from database.seed import ACCOUNTS
from main import check_files
from routes.api import dispatch
from routes.server import render_index
from services.quizzes import create_quiz
from services.validation import Error


class UpgradeTests(unittest.TestCase):
    def test_upgrade_preserves_authored_quiz_and_history(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(db, "DB", Path(folder) / "old.sqlite3"):
                self.make_old_database()
                db.initialize()
                db.initialize()
                with db.connection() as conn:
                    quizzes = conn.execute("SELECT active FROM quizzes ORDER BY id")
                    self.assertEqual([q[0] for q in quizzes], [0, 0, 0] + [1] * 7)
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 1)
                    old = conn.execute("SELECT score FROM attempts WHERE id = 1").fetchone()
                    self.assertEqual(old["score"], 2)
                    answer = conn.execute("SELECT value FROM answers WHERE attempt_id = 1").fetchone()
                    self.assertEqual(answer["value"], '"4"')
                    self.assertFalse(conn.execute("PRAGMA foreign_key_check").fetchall())

    @staticmethod
    def make_old_database():
        with db.connection() as conn:
            conn.executescript(db.SCHEMA.read_text(encoding="utf-8"))
            conn.executemany(
                "INSERT INTO users(login, password_hash, name, role) VALUES(?, ?, ?, ?)",
                [(login, "hash", name, role) for login, _, name, role in ACCOUNTS],
            )
            for title in ("Основы веб-разработки", "Базы данных и SQL", "Основы Python", "Мой тест"):
                create_quiz(conn, 1, {
                    "title": title, "minutes": 2,
                    "questions": [{"kind": "text", "prompt": "2 + 2", "solution": "4", "points": 2}],
                })
            student = {"id": 2, "role": "student"}
            attempt = dispatch(conn, student, "start", {"id": 1})
            dispatch(conn, student, "finish", {"id": attempt["id"], "answers": {"1": "4"}})

    def test_catalog(self):
        self.assertEqual(len({quiz["theme"] for quiz in CATALOG}), 4)
        self.assertEqual(sum(len(quiz["questions"]) for quiz in CATALOG), 35)

    def test_student_cannot_publish(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(db, "DB", Path(folder) / "roles.sqlite3"), db.connection() as conn:
                conn.executescript(db.SCHEMA.read_text(encoding="utf-8"))
                with self.assertRaises(Error) as error:
                    dispatch(conn, {"id": 2, "role": "student"}, "create", CATALOG[0])
                self.assertEqual(error.exception.status, 403)

    def test_pages(self):
        check_files()
        html = render_index().decode()
        for screen in ("login", "layout", "overview", "catalog", "builder", "attempt", "reports", "review"):
            self.assertIn(f'<template id="{screen}">', html)
