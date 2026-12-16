def capitalize_words(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("Ожидается строка")
    return text.title()