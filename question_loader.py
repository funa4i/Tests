import json
from pathlib import Path
from typing import Any

from models import Question


class QuestionLoadError(Exception):
    """Ошибка, из-за которой загрузку нельзя продолжать."""


def load_questions_from_folder(folder_path: str | Path) -> tuple[list[Question], list[str]]:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise QuestionLoadError("Папка не выбрана или её не получилось открыть.")

    json_files = sorted(folder.glob("*.json"))
    if not json_files:
        raise QuestionLoadError("В этой папке нет файлов с вопросами .json.")

    questions: list[Question] = []
    warnings: list[str] = []

    for file_path in json_files:
        file_questions, file_warnings = load_questions_from_file(file_path, strict_file=False)
        questions.extend(file_questions)
        warnings.extend(file_warnings)

    return questions, warnings


def load_questions_from_file(
    file_path: str | Path,
    *,
    strict_file: bool = True,
) -> tuple[list[Question], list[str]]:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise QuestionLoadError("Файл не выбран или его не получилось открыть.")

    if path.suffix.lower() != ".json":
        raise QuestionLoadError("Нужен файл с расширением .json.")

    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        message = f"{path.name}: файл не удалось прочитать."
        if strict_file:
            raise QuestionLoadError(message) from exc
        return [], [message]

    return load_questions_from_text(path.name, content, strict_file=strict_file)


def load_questions_from_text(
    file_name: str,
    content: str,
    *,
    strict_file: bool = True,
) -> tuple[list[Question], list[str]]:
    try:
        raw_data = json.loads(content)
    except json.JSONDecodeError as exc:
        message = f"{file_name}: JSON сломан около строки {exc.lineno}, колонка {exc.colno}."
        if strict_file:
            raise QuestionLoadError(message) from exc
        return [], [message]

    try:
        return _parse_lecture_file(raw_data, file_name)
    except QuestionLoadError as exc:
        if strict_file:
            raise
        return [], [f"{exc} Пропускаю файл целиком."]


def _parse_lecture_file(data: Any, file_name: str) -> tuple[list[Question], list[str]]:
    if not isinstance(data, dict):
        raise QuestionLoadError(f"{file_name}: в корне JSON должен быть объект.")

    lecture_id = data.get("lecture_id")
    lecture_title = data.get("lecture_title")
    raw_questions = data.get("questions")

    if not isinstance(lecture_id, str) or not lecture_id.strip():
        raise QuestionLoadError(f"{file_name}: нет нормального lecture_id.")
    if not isinstance(lecture_title, str) or not lecture_title.strip():
        raise QuestionLoadError(f"{file_name}: нет нормального lecture_title.")
    if not isinstance(raw_questions, list):
        raise QuestionLoadError(f"{file_name}: поле questions должно быть списком.")

    questions: list[Question] = []
    warnings: list[str] = []

    for index, raw_question in enumerate(raw_questions, start=1):
        question, warning = _parse_question(
            raw_question,
            file_name=file_name,
            index=index,
            lecture_id=lecture_id.strip(),
            lecture_title=lecture_title.strip(),
        )
        if question is None:
            warnings.append(warning)
        else:
            questions.append(question)

    return questions, warnings


def _parse_question(
    raw_question: Any,
    *,
    file_name: str,
    index: int,
    lecture_id: str,
    lecture_title: str,
) -> tuple[Question | None, str]:
    prefix = f"{file_name}, вопрос #{index}"

    if not isinstance(raw_question, dict):
        return None, f"{prefix}: вопрос должен быть объектом, пропускаю."

    question_id = raw_question.get("id")
    text = raw_question.get("question")
    options = raw_question.get("options")
    answer = raw_question.get("answer")
    explanation = raw_question.get("explanation", "")

    if not isinstance(question_id, str) or not question_id.strip():
        return None, f"{prefix}: нет id вопроса, пропускаю."
    if not isinstance(text, str) or not text.strip():
        return None, f"{prefix}: нет текста вопроса, пропускаю."
    if not isinstance(options, list):
        return None, f"{prefix}: options должен быть списком, пропускаю."
    if not isinstance(answer, str) or not answer.strip():
        return None, f"{prefix}: нет правильного ответа, пропускаю."
    if explanation is None:
        explanation = ""
    if not isinstance(explanation, str):
        return None, f"{prefix}: explanation должен быть строкой, пропускаю."

    clean_options = [option.strip() for option in options if isinstance(option, str) and option.strip()]

    # Убираем случайные повторы, сохраняя порядок из файла.
    clean_options = list(dict.fromkeys(clean_options))

    if len(clean_options) < 2:
        return None, f"{prefix}: меньше двух вариантов ответа, пропускаю."

    clean_answer = answer.strip()
    if clean_answer not in clean_options:
        return None, f"{prefix}: правильный ответ не найден среди вариантов, пропускаю."

    question = Question(
        id=question_id.strip(),
        text=text.strip(),
        options=clean_options,
        answer=clean_answer,
        explanation=explanation.strip(),
        lecture_id=lecture_id,
        lecture_title=lecture_title,
    )
    return question, ""
