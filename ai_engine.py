import os
import json
import re
import google.generativeai as genai

genai.configure(api_key=os.environ["GEMINI_API_KEY"])
MODEL_NAME = "gemini-2.0-flash"  # fast + generous free tier; check current free-tier model at ai.google.dev if this changes

PROMPT_TEMPLATE = """You are an expert quiz-question writer for competitive exam students in India.

Create {num_questions} multiple-choice questions from the CONTENT below.
Difficulty: {difficulty}
Language: {language}

Rules:
- Each question must have exactly 4 options.
- Options must be short (under 90 characters each, Telegram poll limit).
- Question text must be under 290 characters (Telegram poll limit).
- Only one correct option.
- Add a short 1-2 line explanation for the correct answer.
- Do not repeat questions. Base them only on the CONTENT given.
- Return ONLY valid JSON, no markdown, no commentary, in this exact structure:

{{
  "topic": "short topic title",
  "questions": [
    {{
      "question": "...",
      "options": ["...", "...", "...", "..."],
      "correct_index": 0,
      "explanation": "..."
    }}
  ]
}}

CONTENT:
{content}
"""


def _extract_json(text):
    text = text.strip()
    text = re.sub(r"^```json\s*|^```\s*|```$", "", text, flags=re.MULTILINE).strip()
    return json.loads(text)


def generate_quiz(content, num_questions=5, difficulty="medium", language="Hinglish"):
    model = genai.GenerativeModel(MODEL_NAME)
    prompt = PROMPT_TEMPLATE.format(
        num_questions=num_questions,
        difficulty=difficulty,
        language=language,
        content=content[:15000],  # keep prompt within safe bounds
    )
    response = model.generate_content(prompt)
    data = _extract_json(response.text)

    # basic validation / cleanup so bad AI output doesn't crash the bot
    cleaned = []
    for q in data.get("questions", []):
        opts = q.get("options", [])
        if len(opts) != 4:
            continue
        if not (0 <= q.get("correct_index", -1) < 4):
            continue
        q["question"] = q["question"][:290]
        q["options"] = [o[:90] for o in opts]
        cleaned.append(q)
    data["questions"] = cleaned
    return data


def generate_quiz_from_image(image_bytes, num_questions=5, difficulty="medium", language="Hinglish"):
    """For scanned notes / photos of text — uses Gemini vision."""
    model = genai.GenerativeModel(MODEL_NAME)
    prompt = PROMPT_TEMPLATE.format(
        num_questions=num_questions,
        difficulty=difficulty,
        language=language,
        content="[content is in the attached image — read the text from it]",
    )
    response = model.generate_content([
        prompt,
        {"mime_type": "image/jpeg", "data": image_bytes},
    ])
    data = _extract_json(response.text)
    cleaned = []
    for q in data.get("questions", []):
        opts = q.get("options", [])
        if len(opts) != 4:
            continue
        if not (0 <= q.get("correct_index", -1) < 4):
            continue
        q["question"] = q["question"][:290]
        q["options"] = [o[:90] for o in opts]
        cleaned.append(q)
    data["questions"] = cleaned
    return data
