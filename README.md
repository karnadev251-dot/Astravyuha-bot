# ASTRAVYUHA Quiz Bot — Free Starter Version

Ye ek working core hai: text/photo se AI quiz banega, Telegram ke native
quiz-poll feature se chalega (auto correct-answer marking), XP/level system,
aur group leaderboard. Baad mein isme aur features (OCR PDF, flashcards,
admin panel etc.) add kar sakte hain.

## 1. Free cheeze chahiye

1. **Telegram Bot Token** — Telegram par [@BotFather](https://t.me/BotFather)
   ko `/newbot` bhejo, naam do, token milega. Bilkul free.
2. **Gemini API Key** — [aistudio.google.com](https://aistudio.google.com/app/apikey)
   par jaake free API key banao (free tier: har din generous limit).

## 2. Local setup (apne computer par test karne ke liye)

```bash
pip install -r requirements.txt

# environment variables set karo
export TELEGRAM_BOT_TOKEN="your_bot_token_here"
export GEMINI_API_KEY="your_gemini_key_here"

python main.py
```

Bot chalu ho jayega — Telegram par apne bot ko `/start` bhejo.

## 3. Free hosting (24x7 chalane ke liye)

Local machine band karne par bot bhi ruk jayega, isliye free hosting use karo:

- **Render.com** (recommended, free tier) — "Background Worker" banao,
  is repo ko connect karo, environment variables (`TELEGRAM_BOT_TOKEN`,
  `GEMINI_API_KEY`) dashboard mein daalo, start command: `python main.py`
- **Railway.app** — same tarah, free trial credit ke saath.
- **PythonAnywhere** — free "Always-on task" ke through bhi chala sakte ho
  (kuchh limits ke saath).

Note: SQLite (`astravyuha.db`) file-based hai — free hosting restart hone par
kabhi kabhi reset ho sakta hai. Jab user base badhe, Render ka free Postgres
add kar denge.

## 4. Abhi kya kaam karta hai

- `/start` — welcome + user register
- `/quiz` — text ya photo bhejo → question count (5/10/15/20) → difficulty
  (easy/medium/hard) → AI se quiz banega → Telegram native quiz polls me
  chalega (group mein bhi kaam karta hai, sabka answer track hota hai)
- `/profile` — XP, level, accuracy, best score
- `/leaderboard` — top XP scorers
- `/cancel` — quiz banate waqt cancel karne ke liye

## 5. Aage kya add kar sakte hain (agla phase)

- PDF upload se quiz (text extract karke ai_engine.py ko bhejna hai)
- Revision/Weakness/Speed mode
- Streaks, badges, rank titles
- Admin commands (broadcast, ban, usage stats)
- Save/replay quiz by ID, shareable quiz links, QR code

Jab ye base chal jaye aur test ho jaye, bolna — inme se jo priority ho
wo agla banate hain.
