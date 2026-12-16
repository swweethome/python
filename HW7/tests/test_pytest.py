from datetime import datetime
from unittest.mock import Mock, patch

import pytest
import requests

from text_utils import is_palindrome, word_count, greeting, get_quote

@pytest.mark.parametrize("text, expected", [
    ("казак", True),
    ("Я иду с мечем, судия!", True),
    ("Программирование", False),
    ("", True),
    ("LeVeL", True),
    ("12321", True),
    ("12345", False),
    ("!!!", True),
], ids=[
    "simple_palindrome",
    "phrase_with_punctuation",
    "not_palindrome",
    "empty_string",
    "mixed_case",
    "numeric_palindrome",
    "numeric_not_palindrome",
    "only_punctuation",
])
def test_palindrome_parametrized(text, expected):
    assert is_palindrome(text) == expected

def test_word_count_repeated_words():
    assert word_count("код код тест код") == {
        "код": 3,
        "тест": 1
    }


def test_word_count_case_insensitive():
    assert word_count("Python PYTHON python") == {
        "python": 3
    }


def test_word_count_punctuation():
    assert word_count("Привет, мир! Привет.") == {
        "привет": 2,
        "мир": 1
    }


def test_word_count_empty():
    assert word_count("") == {}


def test_word_count_only_spaces():
    assert word_count("   ") == {}


def test_word_count_only_punctuation():
    assert word_count("!!! ... ??? ,,,") == {}


def test_word_count_invalid_type():
    with pytest.raises(TypeError, match="Ожидается строка"):
        word_count(123)


def test_word_count_long_text(long_text):
    result = word_count(long_text)

    assert result["python"] == 3
    assert result["тесты"] == 3
    assert result["помогают"] == 1


def test_palindrome_long_text(long_text):
    assert is_palindrome(long_text) is False


@pytest.mark.parametrize("hour, expected", [
    (0, "Доброе утро"),
    (8, "Доброе утро"),
    (11, "Доброе утро"),
    (12, "Добрый день"),
    (15, "Добрый день"),
    (17, "Добрый день"),
    (18, "Добрый вечер"),
    (21, "Добрый вечер"),
    (23, "Добрый вечер"),
], ids=[
    "midnight",
    "morning",
    "morning_boundary",
    "day_start",
    "afternoon",
    "day_boundary",
    "evening_start",
    "evening",
    "end_of_day",
])
def test_greeting(hour, expected):
    with patch("text_utils.datetime") as mock_datetime:
        mock_datetime.now.return_value = datetime(
            2026, 12, 16, hour, 0
        )

        assert greeting() == expected

def test_get_quote_success():
    mock_response = Mock()
    mock_response.json.return_value = {
        "text": "Знание — сила."
    }

    with patch("text_utils.requests.get",
               return_value=mock_response) as mock_get:

        result = get_quote()

        assert result == "Знание — сила."

        mock_get.assert_called_once_with(
            "https://api.example.com/quote"
        )

        mock_response.raise_for_status.assert_called_once_with()
        mock_response.json.assert_called_once_with()


def test_get_quote_http_error():
    mock_response = Mock()
    mock_response.raise_for_status.side_effect = (
        requests.HTTPError("503 Service Unavailable")
    )

    with patch("text_utils.requests.get",
               return_value=mock_response) as mock_get:

        with pytest.raises(requests.HTTPError, match="503"):
            get_quote()

        mock_get.assert_called_once_with(
            "https://api.example.com/quote"
        )

        mock_response.raise_for_status.assert_called_once_with()
        mock_response.json.assert_not_called()

@pytest.mark.parametrize("text, expected", [
    ("привет мир", "Привет Мир"),
    ("hELLO wORLD", "Hello World"),
    ("python, тесты!", "Python, Тесты!"),
    ("  привет   мир  ", "  Привет   Мир  "),
    ("hello\nworld", "Hello\nWorld"),
    ("", ""),
    ("123 python", "123 Python"),
    ("hello-world", "Hello-World"),
], ids=[
    "russian_text",
    "mixed_case",
    "punctuation",
    "multiple_spaces",
    "new_line",
    "empty_string",
    "numbers",
    "hyphen",
])
def test_capitalize_words(text, expected):
    from text_utils import capitalize_words

    assert capitalize_words(text) == expected


def test_capitalize_words_invalid_type():
    from text_utils import capitalize_words

    with pytest.raises(TypeError, match="Ожидается строка"):
        capitalize_words(123)

