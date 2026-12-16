def _validate_text(text: str) -> None:
    if not isinstance(text, str):
        raise TypeError("Ожидается строка")


def capitalize_words(text: str) -> str:
    _validate_text(text)
    return text.title()