import requests
from datetime import datetime

def _validate_text(text: str) -> None:
    if not isinstance(text, str):
        raise TypeError("Ожидается строка")


def is_palindrome(text: str) -> bool:
    cleaned = "".join(ch.lower() for ch in text if ch.isalnum())
    return cleaned == cleaned[::-1]


def word_count(text: str) -> dict:
    _validate_text(text)

    result = {}
    for word in text.lower().split():
        word = word.strip(".,!?")
        if word:
            result[word] = result.get(word, 0) + 1
    return result


def greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Доброе утро"
    elif hour < 18:
        return "Добрый день"
    return "Добрый вечер"


def get_quote() -> str:
    response = requests.get("https://api.example.com/quote")
    response.raise_for_status()
    return response.json()["text"]

def capitalize_words(text: str) -> str:
    _validate_text(text)
    return text.title()

