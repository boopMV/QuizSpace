CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    login TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('teacher','student'))
);
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY,
    teacher_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    minutes INTEGER NOT NULL CHECK(minutes BETWEEN 1 AND 180),
    theme TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY,
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
    prompt TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('one','many','text')),
    points INTEGER NOT NULL CHECK(points BETWEEN 1 AND 100),
    solution TEXT
);
CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    label TEXT NOT NULL,
    correct INTEGER NOT NULL CHECK(correct IN (0,1))
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES users(id),
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
    started REAL NOT NULL,
    deadline REAL NOT NULL,
    finished REAL,
    score INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON attempts(student_id,quiz_id) WHERE finished IS NULL;
CREATE TABLE IF NOT EXISTS answers (
    attempt_id INTEGER NOT NULL REFERENCES attempts(id),
    question_id INTEGER NOT NULL REFERENCES questions(id),
    value TEXT NOT NULL,
    earned INTEGER,
    PRIMARY KEY (attempt_id, question_id)
);
