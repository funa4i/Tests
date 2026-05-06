from pathlib import Path

from models import AnswerRecord, Question
from question_loader import QuestionLoadError, load_questions_from_file, load_questions_from_folder
from test_engine import TestEngine, TestEngineError


DEFAULT_TEST_SIZE = 25


class ConsoleApp:
    def __init__(self) -> None:
        self.questions: list[Question] = []
        self.file_mode = False

    def run(self) -> None:
        print("Подготовка к тестированию по лекциям")
        print("1 - выбрать папку с JSON-файлами")
        print("2 - выбрать один JSON-файл и пройти все вопросы")

        mode = self._ask_choice("Выбери режим: ", ["1", "2"])
        if mode == "1":
            self._load_folder()
        else:
            self._load_file()

    def _load_folder(self) -> None:
        folder_path = input("Путь к папке: ").strip()
        if not folder_path:
            print("Папку не выбрали. Запусти программу ещё раз и укажи путь.")
            return

        try:
            questions, warnings = load_questions_from_folder(Path(folder_path))
        except QuestionLoadError as exc:
            print(f"Не получилось загрузить вопросы: {exc}")
            return

        if not self._accept_loaded_questions(questions, warnings):
            return

        question_count = self._resolve_question_count_for_folder(len(questions))
        if question_count is None:
            print("Ок, тест не запускаю.")
            return

        self.questions = questions
        self.file_mode = False
        self._start_test(question_count)

    def _load_file(self) -> None:
        file_path = input("Путь к JSON-файлу: ").strip()
        if not file_path:
            print("Файл не выбрали. Запусти программу ещё раз и укажи путь.")
            return

        try:
            questions, warnings = load_questions_from_file(Path(file_path))
        except QuestionLoadError as exc:
            print(f"Не получилось загрузить файл: {exc}")
            return

        if not self._accept_loaded_questions(questions, warnings):
            return

        self.questions = questions
        self.file_mode = True
        self._start_test(len(questions))

    def _accept_loaded_questions(self, questions: list[Question], warnings: list[str]) -> bool:
        if warnings:
            print("\nПредупреждения при загрузке:")
            for warning in warnings:
                print(f"- {warning}")

        if not questions:
            print("\nВалидных вопросов нет. Проверь формат JSON.")
            return False

        return True

    def _resolve_question_count_for_folder(self, total_questions: int) -> int | None:
        if total_questions >= DEFAULT_TEST_SIZE:
            return DEFAULT_TEST_SIZE

        print(f"\nНашлось только {total_questions} вопросов, а обычно нужно 25.")
        answer = self._ask_choice("Пройти тест из всех доступных? да/нет: ", ["да", "нет", "д", "н"])
        if answer in {"да", "д"}:
            return total_questions
        return None

    def _start_test(self, question_count: int) -> None:
        try:
            engine = TestEngine(self.questions, question_count)
        except TestEngineError as exc:
            print(f"Тест не запустился: {exc}")
            return

        while not engine.is_finished:
            test_question = engine.get_current_question()
            print("\n" + "=" * 72)
            print(f"Вопрос {engine.current_number} из {engine.total_questions}")
            print(test_question.question.text)

            for index, option in enumerate(test_question.options, start=1):
                print(f"{index}. {option}")

            selected_index = self._ask_answer_number(len(test_question.options))
            selected_answer = test_question.options[selected_index - 1]
            record = engine.submit_answer(selected_answer)
            self._print_feedback(record)
            engine.move_next()

            if not engine.is_finished:
                input("\nНажми Enter, чтобы перейти дальше...")

        self._print_result(engine)

    def _print_feedback(self, record: AnswerRecord) -> None:
        question = record.question
        print("\nВерно." if record.is_correct else "\nОшибка.")
        print(f"Правильный ответ: {question.answer}")
        print(f"Лекция: {question.lecture_title} ({question.lecture_id})")
        if question.explanation:
            print(f"Пояснение: {question.explanation}")

    def _print_result(self, engine: TestEngine) -> None:
        result = engine.get_result()
        print("\n" + "=" * 72)
        print("Итог")
        print(f"Правильных ответов: {result.correct}")
        print(f"Ошибок: {result.wrong}")
        print(f"Результат: {result.percent:.1f}%")

        if not result.mistakes:
            print("\nОшибок нет.")
            return

        print("\nВопросы с ошибками:")
        for index, mistake in enumerate(result.mistakes, start=1):
            print(f"{index}. {mistake.question.text}")
            print(f"   Твой ответ: {mistake.selected_answer}")
            print(f"   Правильный ответ: {mistake.question.answer}")
            print(f"   Лекция: {mistake.question.lecture_title}")

    def _ask_answer_number(self, option_count: int) -> int:
        while True:
            raw_value = input("Твой ответ: ").strip()
            if not raw_value.isdigit():
                print("Нужно ввести номер варианта.")
                continue

            number = int(raw_value)
            if 1 <= number <= option_count:
                return number

            print("Такого варианта нет. Попробуй ещё раз.")

    def _ask_choice(self, prompt: str, allowed_values: list[str]) -> str:
        allowed = {value.lower() for value in allowed_values}
        while True:
            value = input(prompt).strip().lower()
            if value in allowed:
                return value
            print("Не понял выбор. Введи один из вариантов.")
