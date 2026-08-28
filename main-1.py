import os
import uuid
import logging
import asyncio
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    PollAnswerHandler, ConversationHandler, ContextTypes, filters,
)

import database as db
import ai_engine

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("astravyuha")

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

# conversation states
WAIT_CONTENT, WAIT_COUNT, WAIT_DIFFICULTY = range(3)

XP_PER_CORRECT = 10
XP_PER_WRONG = 2  # small XP just for attempting


# ---------- basic commands ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db.get_or_create_user(user.id, user.username or user.first_name)
    await update.message.reply_text(
        "🅰️ *ASTRAVYUHA Quiz Bot* mein aapka swagat hai!\n\n"
        "Learn. Challenge. Master.\n\n"
        "📌 *Commands:*\n"
        "/quiz - Kisi bhi text/photo se AI quiz banao\n"
        "/profile - Apna XP, level aur stats dekho\n"
        "/leaderboard - Top scorers dekho\n"
        "/help - Sab commands\n\n"
        "Shuru karne ke liye /quiz bhejo.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/quiz - naya AI quiz banao (text ya photo se)\n"
        "/profile - apna progress dekho\n"
        "/leaderboard - is chat ka leaderboard\n"
        "/cancel - chal rahi quiz creation cancel karo"
    )


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    stats = db.get_user_stats(user.id) or db.get_or_create_user(user.id, user.username)
    xp = stats["xp"]
    level = xp // 500 + 1
    accuracy = 0
    if stats["questions_answered"]:
        accuracy = round(100 * stats["correct_answers"] / stats["questions_answered"])
    await update.message.reply_text(
        f"👤 *{user.first_name}*\n"
        f"Level {level} | {xp} XP\n\n"
        f"Quizzes Attempted: {stats['quizzes_attempted']}\n"
        f"Questions Answered: {stats['questions_answered']}\n"
        f"Accuracy: {accuracy}%\n"
        f"Best Score: {stats['best_score']}",
        parse_mode=ParseMode.MARKDOWN,
    )


async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = db.get_leaderboard(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("Abhi tak koi score nahi hai. Pehla quiz khelo!")
        return
    text = "🏆 *Leaderboard*\n\n"
    medals = ["🥇", "🥈", "🥉"]
    for i, r in enumerate(rows):
        prefix = medals[i] if i < 3 else f"{i+1}."
        text += f"{prefix} @{r['username'] or 'user'} — {r['xp']} XP\n"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ---------- quiz creation conversation ----------

async def quiz_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📄 Quiz banane ke liye content bhejo:\n"
        "- Text paste karo, YA\n"
        "- Kisi notes/page ki photo bhejo\n\n"
        "/cancel se rok sakte ho."
    )
    return WAIT_CONTENT


async def quiz_receive_content(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
        image_bytes = await photo_file.download_as_bytearray()
        context.user_data["content_type"] = "image"
        context.user_data["content"] = bytes(image_bytes)
    elif update.message.text:
        context.user_data["content_type"] = "text"
        context.user_data["content"] = update.message.text
    else:
        await update.message.reply_text("Text ya photo bhejo.")
        return WAIT_CONTENT

    keyboard = [[
        InlineKeyboardButton("5", callback_data="count_5"),
        InlineKeyboardButton("10", callback_data="count_10"),
        InlineKeyboardButton("15", callback_data="count_15"),
        InlineKeyboardButton("20", callback_data="count_20"),
    ]]
    await update.message.reply_text(
        "Kitne questions chahiye?", reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return WAIT_COUNT


async def quiz_receive_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["num_questions"] = int(query.data.split("_")[1])

    keyboard = [[
        InlineKeyboardButton("Easy", callback_data="diff_easy"),
        InlineKeyboardButton("Medium", callback_data="diff_medium"),
        InlineKeyboardButton("Hard", callback_data="diff_hard"),
    ]]
    await query.edit_message_text("Difficulty level?", reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_DIFFICULTY


async def quiz_receive_difficulty(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    difficulty = query.data.split("_")[1]
    await query.edit_message_text("🤖 AI quiz bana raha hai... ek pal ruko.")

    content = context.user_data["content"]
    content_type = context.user_data["content_type"]
    num_questions = context.user_data["num_questions"]

    try:
        if content_type == "image":
            data = await asyncio.to_thread(
                ai_engine.generate_quiz_from_image, content, num_questions, difficulty
            )
        else:
            data = await asyncio.to_thread(
                ai_engine.generate_quiz, content, num_questions, difficulty
            )
    except Exception as e:
        log.exception("quiz generation failed")
        await query.message.reply_text(
            "⚠️ Quiz banane mein error aaya. Content chota karke ya dobara try karo."
        )
        return ConversationHandler.END

    questions = data.get("questions", [])
    if not questions:
        await query.message.reply_text("⚠️ AI se valid questions nahi mile. Dobara try karo.")
        return ConversationHandler.END

    quiz_id = str(uuid.uuid4())[:8]
    import json
    db.save_quiz(quiz_id, update.effective_user.id, data.get("topic", "Quiz"), json.dumps(questions), difficulty)

    await query.message.reply_text(
        f"✅ Quiz ready: *{data.get('topic', 'Quiz')}* ({len(questions)} questions)\n"
        f"Quiz ID: `{quiz_id}`\n\nShuru ho raha hai 👇",
        parse_mode=ParseMode.MARKDOWN,
    )

    chat_id = update.effective_chat.id
    for idx, q in enumerate(questions):
        msg = await context.bot.send_poll(
            chat_id=chat_id,
            question=f"Q{idx+1}. {q['question']}",
            options=q["options"],
            type="quiz",
            correct_option_id=q["correct_index"],
            explanation=q.get("explanation", "")[:200],
            is_anonymous=False,
        )
        db.map_poll(msg.poll.id, quiz_id, idx, q["correct_index"], chat_id)
        await asyncio.sleep(0.5)  # avoid Telegram flood limits

    return ConversationHandler.END


async def quiz_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Quiz creation cancel ho gaya.")
    return ConversationHandler.END


# ---------- poll answer -> XP & score tracking ----------

async def poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.poll_answer
    user = answer.user
    poll_meta = db.get_poll_map(answer.poll_id)
    if not poll_meta:
        return

    db.get_or_create_user(user.id, user.username or user.first_name)
    correct = bool(answer.option_ids) and answer.option_ids[0] == poll_meta["correct_option"]

    db.add_xp(user.id, XP_PER_CORRECT if correct else XP_PER_WRONG, correct=correct)
    db.update_score(poll_meta["quiz_id"], user.id, poll_meta["chat_id"], correct)


# ---------- tiny web server so Render's free "Web Service" health check passes ----------

class _PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ASTRAVYUHA bot is running")

    def log_message(self, format, *args):
        pass  # keep logs clean


def _run_ping_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), _PingHandler)
    server.serve_forever()


# ---------- main ----------

def main():
    threading.Thread(target=_run_ping_server, daemon=True).start()
    db.init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("quiz", quiz_start)],
        states={
            WAIT_CONTENT: [MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, quiz_receive_content)],
            WAIT_COUNT: [CallbackQueryHandler(quiz_receive_count, pattern="^count_")],
            WAIT_DIFFICULTY: [CallbackQueryHandler(quiz_receive_difficulty, pattern="^diff_")],
        },
        fallbacks=[CommandHandler("cancel", quiz_cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("leaderboard", leaderboard))
    app.add_handler(conv)
    app.add_handler(PollAnswerHandler(poll_answer))

    log.info("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
