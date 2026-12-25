import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import connection as db
from routes.api import dispatch
from services.authentication import authenticate
from services.quizzes import create_quiz
from services.validation import Error


class QuizTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.original = db.DB
        db.DB = Path(cls.temp.name) / "sample.sqlite3"
        db.initialize()

    @classmethod
    def tearDownClass(cls):
        db.DB = cls.original
        cls.temp.cleanup()

    def setUp(self):
        self.conn = db.sqlite3.connect(db.DB)
        self.conn.row_factory = db.sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.addCleanup(self.conn.close)
        self.addCleanup(self.conn.rollback)

    def call(self, action, uid=2, **args):
        user = self.conn.execute("SELECT id,name,role FROM users WHERE id=?", (uid,)).fetchone()
        return dispatch(self.conn, user, action, args)

    def test_password(self):
        self.assertEqual(authenticate(self.conn, " TEACHER ", "space2026"), 1)
        with self.assertRaises(Error):
            authenticate(self.conn, "student", "wrong")

    def test_seed(self):
        student = self.call("home")
        teacher = self.call("home", 1)
        self.assertEqual(student["user"]["name"], "Михайлов Сергей")
        self.assertEqual(teacher["user"]["name"], "Евгений Губин")
        self.assertEqual(len(student["quizzes"]), 6)
        self.assertEqual(student["quizzes"], teacher["quizzes"])
        self.assertTrue(all(q["active"] and not q["pending"] for q in student["quizzes"]))
        self.assertEqual(sum(q["count"] for q in student["quizzes"]), 35)
        self.assertEqual(student["results"], [])
        self.assertEqual(teacher["results"], [])
        for table in ("attempts", "answers"):
            self.assertEqual(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
        self.assertFalse(self.conn.execute("PRAGMA foreign_key_check").fetchall())

    def test_create_and_mark(self):
        quiz = self.call("create", 1, title="Проверка", minutes=3, theme="algorithm", questions=[
            dict(kind="one", prompt="2 + 2", points=1, options=["3", "4"], correct=[1]),
            dict(kind="many", prompt="Чётные", points=2, options=["2", "7", "4"], correct=[0, 2]),
            dict(kind="text", prompt="Столица РФ", points=3, solution="Москва")
        ])
        attempt = self.call("start", id=quiz["id"])
        self.assertTrue(all("solution" not in q for q in attempt["questions"]))
        ids = [str(q["id"]) for q in attempt["questions"]]
        values = dict(zip(ids, [[1], [2, 0], "  МОСКВА  "]))
        result = self.call("finish", id=attempt["id"], answers=values)
        self.assertEqual(result["score"], 6)
        self.assertEqual(self.call("home", 1)["results"][0]["score"], 6)
        self.assertEqual(self.call("detail", 1, id=attempt["id"])["score"], 6)
        self.assertEqual(self.call("finish", id=attempt["id"], answers={ids[0]: [0]})["score"], 6)

    def test_resume_and_expire(self):
        a = self.call("start", id=3)
        first, second = [str(q["id"]) for q in a["questions"][:2]]
        self.call("save", id=a["id"], answers={first: [1]})
        again = self.call("start", id=3)
        self.assertEqual(again["id"], a["id"])
        self.assertEqual(again["deadline"], a["deadline"])
        with patch("time.time", return_value=a["deadline"] + 1):
            result = self.call("finish", id=a["id"], answers={second: [0, 2]})
            self.assertEqual(result["score"], 1)
            self.assertEqual(result["finished"], a["deadline"])
            self.assertNotEqual(self.call("start", id=3)["id"], a["id"])

    def test_other_students_results_are_private(self):
        aid = self.call("start", id=3)["id"]
        for action in ["save", "finish", "detail"]:
            with self.assertRaises(Error):
                self.call(action, 3, id=aid)
        with self.assertRaises(Error):
            self.call("detail", 1, id=aid)
        self.call("finish", id=aid)
        with self.assertRaises(Error):
            self.call("detail", 3, id=aid)
        self.assertNotIn(aid, [a["id"] for a in self.call("home", 3)["results"]])

    def test_roles(self):
        for action, uid in [("create", 2), ("archive", 2), ("delete", 2), ("start", 1)]:
            with self.assertRaises(Error) as err:
                self.call(action, uid, id=1)
            self.assertEqual(err.exception.status, 403)

    def test_archive(self):
        self.call("start", id=3)
        self.call("archive", 1, id=3)
        self.assertEqual(len(self.call("home", 3)["quizzes"]), 5)
        self.assertEqual(len(self.call("home")["quizzes"]), 6)
        with self.assertRaises(Error):
            self.call("start", 3, id=3)
        self.call("archive", 1, id=3)
        self.assertEqual(len(self.call("home", 3)["quizzes"]), 6)

    def test_delete_own_published_quiz(self):
        quiz = self.call("home", 1)["quizzes"][0]
        self.call("delete", 1, id=quiz["id"], title=quiz["title"])
        for uid in (1, 2):
            self.assertNotIn(quiz["id"], [q["id"] for q in self.call("home", uid)["quizzes"]])
        with self.assertRaises(Error) as error:
            self.call("delete", 1, id=quiz["id"])
        self.assertEqual(error.exception.status, 404)

    def test_delete_checks_owner_and_title(self):
        other = self.conn.execute(
            "INSERT INTO users(login,password_hash,name,role) VALUES('other','hash','Иван','teacher')"
        ).lastrowid
        with self.assertRaises(Error) as error:
            self.call("delete", other, id=3)
        self.assertEqual(error.exception.status, 404)
        with self.assertRaises(Error) as error:
            self.call("delete", 1, id=3, title="Другое название")
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(len(self.call("home", 1)["quizzes"]), 6)

    def test_delete_waits_for_all_students(self):
        a = self.call("start", id=3)
        b = self.call("start", 3, id=3)
        self.call("finish", id=a["id"])
        for archived in (False, True):
            if archived:
                self.call("archive", 1, id=3)
            with self.assertRaises(Error) as error:
                self.call("delete", 1, id=3)
            self.assertEqual(error.exception.status, 409)
            self.assertEqual(len(self.call("home", 1)["results"]), 1)
        self.call("finish", 3, id=b["id"])
        self.call("delete", 1, id=3)
        self.assertEqual(self.call("home", 1)["results"], [])

    def test_delete_archived_quiz_preserves_other_results(self):
        keep = self.call("start", id=3)
        key = str(keep["questions"][0]["id"])
        result = self.call("finish", id=keep["id"], answers={key: [1]})
        remove = self.call("start", id=4)
        question = remove["questions"][0]
        value = "ответ" if question["kind"] == "text" else [0]
        self.call("finish", id=remove["id"], answers={str(question["id"]): value})
        self.call("archive", 1, id=4)
        self.call("delete", 1, id=4)
        for uid in (1, 2):
            home = self.call("home", uid)
            self.assertEqual(len(home["quizzes"]), 5)
            self.assertEqual([r["id"] for r in home["results"]], [keep["id"]])
        self.assertEqual(self.call("detail", id=keep["id"])["answers"], result["answers"])
        self.assertFalse(self.conn.execute("SELECT 1 FROM questions WHERE quiz_id=4").fetchone())
        self.assertFalse(self.conn.execute("PRAGMA foreign_key_check").fetchall())

    def test_invalid_quiz_rolls_back(self):
        with self.assertRaises(Error):
            with db.connection() as conn:
                create_quiz(conn, 1, dict(title="Проверка", minutes=2, questions=[
                    dict(kind="many", prompt="?", options=["A", "B"], correct=[0], points=1)
                ]))
        self.assertEqual(len(self.call("home")["quizzes"]), 6)

    def test_partial_or_empty_answers(self):
        a = self.call("start", id=3)
        key = str(a["questions"][1]["id"])
        result = self.call("finish", id=a["id"], answers={key: [0]})
        self.assertEqual(result["score"], 0)

    def test_invalid_answers(self):
        a = self.call("start", id=3)
        key = str(a["questions"][0]["id"])
        for invalid in [{key: [1, 2]}, {key: [99]}, {key: [-1]}, {"0": [1]}, {key: "x"}]:
            with self.assertRaises(Error):
                self.call("save", id=a["id"], answers=invalid)


if __name__ == "__main__":
    unittest.main()
