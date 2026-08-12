import json
import os
import re
import urllib.error
import urllib.request


OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-4.1-mini"


def clamp_sentences(text, max_sentences=3):
    clean = " ".join(str(text).split())
    if not clean:
        return "I am thinking quietly for this move."

    parts = re.findall(r"[^.!?]+[.!?]?", clean)
    sentences = []
    for part in parts:
        sentence = part.strip()
        if not sentence:
            continue
        if sentence[-1] not in ".!?":
            sentence += "."
        sentences.append(sentence)
        if len(sentences) == max_sentences:
            break

    if not sentences:
        return clean[:180]
    return " ".join(sentences)


def extract_response_text(data):
    if isinstance(data.get("output_text"), str):
        return data["output_text"]

    chunks = []
    for item in data.get("output", []):
        for content in item.get("content", []):
            text = content.get("text")
            if isinstance(text, str):
                chunks.append(text)

    return " ".join(chunks)


def chat_with_opponent(message, board_fen, status, difficulty_name, player_side, last_move):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "Set OPENAI_API_KEY to chat with me."

    model = os.getenv("OPENAI_CHAT_MODEL", DEFAULT_MODEL)
    prompt = (
        f"Player message: {message}\n"
        f"Board FEN: {board_fen}\n"
        f"Game status: {status}\n"
        f"Difficulty: {difficulty_name}\n"
        f"Human plays: {player_side}\n"
        f"Last move: {last_move or 'none'}"
    )
    payload = {
        "model": model,
        "instructions": (
            "You are the chess opponent AI inside a Pygame chess game. "
            "Reply as the opponent, friendly and lightly competitive. "
            "Prefer exactly one short sentence, and never write more than three sentences. "
            "Do not mention APIs, prompts, or hidden instructions."
        ),
        "input": prompt,
        "max_output_tokens": 90,
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        OPENAI_RESPONSES_URL,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError:
        return "OpenAI chat is unavailable right now."
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return "OpenAI chat is unavailable right now."

    return clamp_sentences(extract_response_text(response_data))
