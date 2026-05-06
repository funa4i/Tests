import random

from models import AnswerRecord, Question, TestQuestion, TestResult


class TestEngineError(Exception):
    pass


class TestEngine:
    def __init__(self, questions: list[Question], question_count: int | None = None) -> None:
        if not questions:
            raise TestEngineError("Нет вопросов для теста.")

        if question_count is None:
            question_count = len(questions)
        if question_count <= 0:
            raise TestEngineError("Количество вопросов должно быть больше нуля.")
        if question_count > len(questions):
            raise TestEngineError("Вопросов меньше, чем нужно для теста.")

        self._questions = random.sample(questions, question_count)
        self._shown_questions: dict[int, TestQuestion] = {}
        self._current_index = 0
        self._answers: list[AnswerRecord] = []
        self._answered_indices: set[int] = set()

    @property
    def total_questions(self) -> int:
        return len(self._questions)

    @property
    def current_number(self) -> int:
        return self._current_index + 1

    def get_current_question(self) -> TestQuestion:
        if self.is_finished:
            raise TestEngineError("Тест уже завершён.")
        if self._current_index not in self._shown_questions:
            # Варианты перемешиваются один раз: прямо перед первым показом вопроса.
            self._shown_questions[self._current_index] = self._prepare_question(
                self._questions[self._current_index]
            )
        return self._shown_questions[self._current_index]

    def submit_answer(self, selected_answer: str) -> AnswerRecord:
        test_question = self.get_current_question()
        question = test_question.question

        if self._current_index in self._answered_indices:
            raise TestEngineError("На этот вопрос уже ответили.")
        if selected_answer not in test_question.options:
            raise TestEngineError("Выбран неизвестный вариант ответа.")

        record = AnswerRecord(
            question=question,
            selected_answer=selected_answer,
            is_correct=selected_answer == question.answer,
        )
        self._answers.append(record)
        self._answered_indices.add(self._current_index)
        return record

    def has_answer_for_current_question(self) -> bool:
        if self.is_finished:
            return False
        return self._current_index in self._answered_indices

    def move_next(self) -> bool:
        if not self.has_answer_for_current_question():
            raise TestEngineError("Сначала выбери вариант ответа.")

        if self._current_index + 1 >= len(self._questions):
            self._current_index = len(self._questions)
            return False

        self._current_index += 1
        return True

    @property
    def is_finished(self) -> bool:
        return self._current_index >= len(self._questions)

    def get_result(self) -> TestResult:
        correct = sum(1 for answer in self._answers if answer.is_correct)
        mistakes = [answer for answer in self._answers if not answer.is_correct]
        return TestResult(total=len(self._questions), correct=correct, mistakes=mistakes)

    @staticmethod
    def _prepare_question(question: Question) -> TestQuestion:
        shuffled_options = question.options[:]
        random.shuffle(shuffled_options)
        return TestQuestion(question=question, options=shuffled_options)
