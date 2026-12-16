# Домашнее задание № 7 — основы тестирования кода на Python

## Цель

Освоить автоматизированное модульное тестирование с `unittest` и `pytest`, параметризацию, фикстуры, подмену зависимостей, разработку методом TDD и измерение покрытия.

## Функциональность

| Функция            | Назначение                                                             |
| ------------------ | ---------------------------------------------------------------------- |
| `is_palindrome`    | Проверка палиндрома без учёта регистра и неалфавитно-цифровых символов |
| `word_count`       | Подсчёт частот слов                                                    |
| `greeting`         | Приветствие в зависимости от часа                                      |
| `get_quote`        | Получение цитаты из HTTP-ответа                                        |
| `capitalize_words` | Преобразование регистра слов методом `str.title()`                     |

## Структура проекта

```text
HW7/
├── text_utils.py
├── tests/
│   ├── test_unittest.py
│   ├── test_pytest.py
│   └── conftest.py
├── tdd/                  # исходники и вывод этапов TDD
├── htmlcov/              # HTML-отчёт покрытия
├── docs/
│   ├── screenshots/
│   ├── evidence/
│   └── DEFENSE_REPORT.md
├── pytest.ini
├── requirements.txt
├── .gitignore
└── README.md
```

## Установка и запуск

Из корня HW7 в PowerShell (Python 3.11 или новее):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_unittest.py -v
.\.venv\Scripts\python.exe -m pytest -v --cov=text_utils --cov-branch --cov-report=term-missing --cov-report=html --cov-fail-under=90
```

На Linux/macOS используйте `python3 -m venv .venv` и `.venv/bin/python` вместо пути к интерпретатору Windows.

Тесты HTTP и времени используют `unittest.mock`, поэтому не требуют доступного внешнего API и не зависят от текущего часа.

## Результаты

На Windows с Python 3.14.3 и pytest 9.2.0 успешно выполнены **42 тестовых случая**. Покрытие 30 операторов и 10 ветвей модуля — **100%**, при требовании не менее 90%.

![Итог тестирования](docs/screenshots/09_coverage_terminal.png)
