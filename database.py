import sqlite3
from contextlib import contextmanager

DB_PATH = "astravyuha.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            xp INTEGER DEFAULT 0,
            quizzes_attempted INTEGER DEFAULT 0,
            questions_answered INTEGER DEFAULT 0,
            correct_answers INTEGER DEFAULT 0,
            best_score INTEGER DEFAULT 0,
            streak INTEGER DEFAULT 0
        )""")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS quizzes (
            quiz_id TEXT PRIMARY KEY,
            creator_id INTEGER,
            topic TEXT,
            questions_json TEXT,
            difficulty TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS poll_map (
            poll_id TEXT PRIMARY KEY,
            quiz_id TEXT,
            question_index INTEGER,
            correct_option INTEGER,
            chat_id INTEGER
        )""")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id TEXT,
            user_id INTEGER,
            chat_id INTEGER,
            score INTEGER DEFAULT 0,
            total INTEGER DEFAULT 0
        )""")


def get_or_create_user(user_id, username):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        if row is None:
            conn.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
            row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        return dict(row)


def add_xp(user_id, xp_gain, correct=False):
    with get_conn() as conn:
        conn.execute("""
            UPDATE users SET xp = xp + ?, questions_answered = questions_answered + 1,
            correct_answers = correct_answers + ?
            WHERE user_id=?
        """, (xp_gain, 1 if correct else 0, user_id))


def record_quiz_attempt(user_id, score, total):
    with get_conn() as conn:
        conn.execute("""
            UPDATE users SET quizzes_attempted = quizzes_attempted + 1,
            best_score = MAX(best_score, ?)
            WHERE user_id=?
        """, (score, user_id))


def save_quiz(quiz_id, creator_id, topic, questions_json, difficulty):
    with get_conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO quizzes (quiz_id, creator_id, topic, questions_json, difficulty)
            VALUES (?, ?, ?, ?, ?)
        """, (quiz_id, creator_id, topic, questions_json, difficulty))


def get_quiz(quiz_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM quizzes WHERE quiz_id=?", (quiz_id,)).fetchone()
        return dict(row) if row else None


def map_poll(poll_id, quiz_id, question_index, correct_option, chat_id):
    with get_conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO poll_map (poll_id, quiz_id, question_index, correct_option, chat_id)
            VALUES (?, ?, ?, ?, ?)
        """, (poll_id, quiz_id, question_index, correct_option, chat_id))


def get_poll_map(poll_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM poll_map WHERE poll_id=?", (poll_id,)).fetchone()
        return dict(row) if row else None


def update_score(quiz_id, user_id, chat_id, correct):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM scores WHERE quiz_id=? AND user_id=? AND chat_id=?",
            (quiz_id, user_id, chat_id)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO scores (quiz_id, user_id, chat_id, score, total) VALUES (?, ?, ?, ?, ?)",
                (quiz_id, user_id, chat_id, 1 if correct else 0, 1)
            )
        else:
            conn.execute(
                "UPDATE scores SET score = score + ?, total = total + 1 WHERE id=?",
                (1 if correct else 0, row["id"])
            )


def get_leaderboard(chat_id, limit=10):
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT u.username, u.xp FROM users u
            ORDER BY u.xp DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_user_stats(user_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        return dict(row) if row else None
