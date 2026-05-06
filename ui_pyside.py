import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from models import AnswerRecord, Question
from question_loader import QuestionLoadError, load_questions_from_file, load_questions_from_folder
from test_engine import TestEngine, TestEngineError


DEFAULT_TEST_SIZE = 25


class AnswerOption(QFrame):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.answer_value = text

        self.setObjectName("answerOption")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        self.radio = QRadioButton()
        self.radio.setProperty("answer_value", text)
        layout.addWidget(self.radio, alignment=Qt.AlignTop)

        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.label.setTextInteractionFlags(Qt.NoTextInteraction)
        self.label.setMinimumWidth(0)
        self.label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout.addWidget(self.label, stretch=1)

        self._set_neutral_style()

    def mousePressEvent(self, event) -> None:  # noqa: ANN001
        if self.radio.isEnabled() and event.button() == Qt.LeftButton:
            self.radio.click()
            event.accept()
            return
        super().mousePressEvent(event)

    def lock(self, *, is_selected: bool, is_correct: bool) -> None:
        self.radio.setEnabled(False)
        self.setCursor(Qt.ArrowCursor)

        if is_correct:
            self.setStyleSheet(
                """
                QFrame#answerOption {
                    background: #e9f7ef;
                    border: 1px solid #2e9d57;
                    border-radius: 6px;
                }
                QLabel {
                    color: #142217;
                    font-weight: 600;
                }
                """
            )
        elif is_selected:
            self.setStyleSheet(
                """
                QFrame#answerOption {
                    background: #fdecec;
                    border: 1px solid #d94f4f;
                    border-radius: 6px;
                }
                QLabel {
                    color: #281313;
                    font-weight: 600;
                }
                """
            )
        else:
            self.setStyleSheet(
                """
                QFrame#answerOption {
                    background: #f7f8fa;
                    border: 1px solid #dde1e7;
                    border-radius: 6px;
                }
                QLabel {
                    color: #30343b;
                }
                """
            )

    def _set_neutral_style(self) -> None:
        self.setStyleSheet(
            """
            QFrame#answerOption {
                background: #ffffff;
                border: 1px solid #dfe3ea;
                border-radius: 6px;
            }
            QFrame#answerOption:hover {
                background: #f6f9ff;
                border-color: #9ab6e8;
            }
            QLabel {
                color: #1e2229;
            }
            """
        )

    def resizeEvent(self, event) -> None:  # noqa: ANN001
        super().resizeEvent(event)
        self._update_text_height()

    def _update_text_height(self) -> None:
        text_width = max(120, self.label.width())
        margins = self.layout().contentsMargins()
        text_rect = self.label.fontMetrics().boundingRect(
            0,
            0,
            text_width,
            1000,
            Qt.TextWordWrap,
            self.answer_value,
        )
        row_height = max(42, text_rect.height() + margins.top() + margins.bottom() + 4)
        self.label.setMinimumHeight(text_rect.height())
        self.setMinimumHeight(row_height)
        self.updateGeometry()


class PySideTestApp:
    def run(self) -> None:
        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        window = TestWindow()
        window.show()
        sys.exit(app.exec())


class TestWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.questions: list[Question] = []
        self.engine: TestEngine | None = None
        self.file_mode = False
        self.answer_group: QButtonGroup | None = None
        self.answer_options: list[AnswerOption] = []

        self.setWindowTitle("Подготовка к тестированию по лекциям")
        self.resize(940, 680)
        self.setMinimumSize(780, 560)

        self._build_layout()
        self._set_feedback("Выбери папку с лекциями или один JSON-файл.")

    def _build_layout(self) -> None:
        root = QWidget()
        root.setObjectName("rootWidget")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        top_panel = QHBoxLayout()
        main_layout.addLayout(top_panel)

        self.folder_button = QPushButton("Выбрать папку")
        self.folder_button.clicked.connect(self.choose_folder)
        top_panel.addWidget(self.folder_button)

        self.file_button = QPushButton("Выбрать JSON-файл")
        self.file_button.clicked.connect(self.choose_file)
        top_panel.addWidget(self.file_button)

        self.restart_button = QPushButton("Новый тест")
        self.restart_button.clicked.connect(self.restart_test)
        top_panel.addWidget(self.restart_button)

        self.source_label = QLabel("")
        self.source_label.setObjectName("sourceLabel")
        self.source_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        top_panel.addWidget(self.source_label, stretch=1)

        self.progress_label = QLabel("")
        self.progress_label.setObjectName("progressLabel")
        main_layout.addWidget(self.progress_label)

        self.question_label = QLabel("Пока тест не запущен.")
        self.question_label.setObjectName("questionLabel")
        self.question_label.setWordWrap(True)
        self.question_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        main_layout.addWidget(self.question_label)

        self.options_box = QGroupBox("Варианты ответа")
        options_box_layout = QVBoxLayout(self.options_box)

        self.options_scroll = QScrollArea()
        self.options_scroll.setWidgetResizable(True)
        self.options_scroll.setFrameShape(QFrame.NoFrame)
        self.options_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.options_scroll.setMinimumHeight(150)
        options_box_layout.addWidget(self.options_scroll)

        self.options_container = QWidget()
        self.options_container.setObjectName("optionsContainer")
        self.options_container.setMinimumWidth(0)
        self.options_scroll.setWidget(self.options_container)

        self.options_layout = QVBoxLayout(self.options_container)
        self.options_layout.setContentsMargins(0, 0, 0, 0)
        self.options_layout.setSpacing(8)
        main_layout.addWidget(self.options_box, stretch=2)

        self.feedback_box = QGroupBox("Разбор ответа")
        feedback_layout = QVBoxLayout(self.feedback_box)

        self.feedback_text = QTextEdit()
        self.feedback_text.setReadOnly(True)
        self.feedback_text.setMinimumHeight(96)
        self.feedback_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        feedback_layout.addWidget(self.feedback_text)
        main_layout.addWidget(self.feedback_box, stretch=1)

        bottom_panel = QHBoxLayout()
        main_layout.addLayout(bottom_panel)

        bottom_panel.addStretch()
        self.next_button = QPushButton("Следующий вопрос")
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self.go_next_question)
        bottom_panel.addWidget(self.next_button)

        self.setStyleSheet(
            """
            QMainWindow {
                background: #f5f6f8;
            }
            QWidget#rootWidget {
                background: #f5f6f8;
                color: #1e2229;
            }
            QLabel {
                color: #1e2229;
                background: transparent;
            }
            QLabel#sourceLabel {
                color: #667085;
            }
            QLabel#progressLabel {
                color: #111827;
                font-weight: 700;
            }
            QLabel#questionLabel {
                color: #111827;
                font-size: 18px;
                font-weight: 700;
            }
            QGroupBox {
                background: #ffffff;
                border: 1px solid #d7dbe2;
                border-radius: 6px;
                color: #1e2229;
                margin-top: 8px;
                padding: 10px;
            }
            QGroupBox::title {
                color: #1e2229;
                background: #f5f6f8;
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
            QPushButton {
                background: #ffffff;
                border: 1px solid #98a2b3;
                border-radius: 4px;
                color: #1e2229;
                padding: 7px 12px;
            }
            QPushButton:hover {
                background: #f2f4f7;
                border-color: #667085;
            }
            QPushButton:pressed {
                background: #e4e7ec;
            }
            QPushButton:disabled {
                background: #eef0f3;
                border-color: #cbd1da;
                color: #8a94a3;
            }
            QRadioButton {
                color: #1e2229;
                padding: 5px;
            }
            QRadioButton::indicator {
                width: 14px;
                height: 14px;
                border: 1px solid #98a2b3;
                border-radius: 7px;
                background: #ffffff;
            }
            QRadioButton::indicator:hover {
                border-color: #3b82f6;
            }
            QRadioButton::indicator:checked {
                background: #2563eb;
                border: 3px solid #ffffff;
            }
            QRadioButton::indicator:disabled {
                background: #eef0f3;
                border-color: #cbd1da;
            }
            QRadioButton::indicator:checked:disabled {
                background: #667085;
                border: 3px solid #f7f8fa;
            }
            QScrollArea {
                background: #ffffff;
                border: none;
            }
            QScrollArea QWidget#optionsContainer {
                background: #ffffff;
            }
            QTextEdit {
                border: 1px solid #d7dbe2;
                border-radius: 4px;
                background: #ffffff;
                color: #1e2229;
                selection-background-color: #bcd7ff;
                selection-color: #111827;
                padding: 8px;
            }
            """
        )

    def choose_folder(self) -> None:
        folder_path = QFileDialog.getExistingDirectory(self, "Выбери папку с JSON-файлами вопросов")
        if not folder_path:
            self._warn("Папка не выбрана", "Папку не выбрали. Ничего страшного, просто выбери ещё раз.")
            return

        try:
            questions, warnings = load_questions_from_folder(folder_path)
        except QuestionLoadError as exc:
            self._error("Не получилось загрузить вопросы", str(exc))
            return

        if not self._check_loaded_questions(questions, warnings):
            return

        question_count = self._resolve_question_count_for_folder(len(questions))
        if question_count is None:
            return

        self.questions = questions
        self.file_mode = False
        self.source_label.setText(f"Папка: {folder_path}")
        self._start_test(question_count)

    def choose_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выбери JSON-файл с вопросами",
            "",
            "JSON-файлы (*.json);;Все файлы (*)",
        )
        if not file_path:
            self._warn("Файл не выбран", "Файл не выбрали. Можно выбрать один JSON-файл или папку.")
            return

        try:
            questions, warnings = load_questions_from_file(file_path)
        except QuestionLoadError as exc:
            self._error("Не получилось загрузить файл", str(exc))
            return

        if not self._check_loaded_questions(questions, warnings):
            return

        self.questions = questions
        self.file_mode = True
        self.source_label.setText(f"Файл: {file_path}")
        self._start_test(len(questions))

    def restart_test(self) -> None:
        if not self.questions:
            self._info("Пока нечего запускать", "Сначала выбери папку или JSON-файл с вопросами.")
            return

        question_count = len(self.questions) if self.file_mode else min(DEFAULT_TEST_SIZE, len(self.questions))
        self._start_test(question_count)

    def _check_loaded_questions(self, questions: list[Question], warnings: list[str]) -> bool:
        if warnings:
            self._show_warnings(warnings)

        if not questions:
            self._error(
                "Нет нормальных вопросов",
                "Файлы вроде нашлись, но валидных вопросов в них нет. Проверь формат JSON.",
            )
            return False

        return True

    def _resolve_question_count_for_folder(self, total_questions: int) -> int | None:
        if total_questions >= DEFAULT_TEST_SIZE:
            return DEFAULT_TEST_SIZE

        answer = QMessageBox.question(
            self,
            "Вопросов меньше 25",
            f"Нашлось только {total_questions} вопросов. Пройти тест из всех доступных?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if answer == QMessageBox.Yes:
            return total_questions
        return None

    def _start_test(self, question_count: int) -> None:
        try:
            self.engine = TestEngine(self.questions, question_count)
        except TestEngineError as exc:
            self._error("Тест не запустился", str(exc))
            return

        self._show_current_question()

    def _show_current_question(self) -> None:
        if self.engine is None:
            return

        test_question = self.engine.get_current_question()
        question = test_question.question
        self.progress_label.setText(f"Вопрос {self.engine.current_number} из {self.engine.total_questions}")
        self.question_label.setText(question.text)
        self.options_box.setVisible(True)
        self._set_feedback("Выбери один вариант. После выбора ответ уже нельзя поменять.")
        self.next_button.setText("Следующий вопрос")
        self.next_button.setEnabled(False)

        self._clear_options()
        self.answer_group = QButtonGroup(self)
        self.answer_group.setExclusive(True)

        for option in test_question.options:
            option_widget = AnswerOption(option)
            option_widget.radio.clicked.connect(self.submit_answer)
            self.options_layout.addWidget(option_widget)
            self.answer_group.addButton(option_widget.radio)
            self.answer_options.append(option_widget)

        self.options_layout.addStretch()

    def submit_answer(self) -> None:
        if self.engine is None or self.answer_group is None:
            return

        selected_button = self.answer_group.checkedButton()
        if selected_button is None or not selected_button.isChecked():
            return

        selected_answer = selected_button.property("answer_value")
        try:
            record = self.engine.submit_answer(str(selected_answer))
        except TestEngineError as exc:
            self._warn("Ответ не принят", str(exc))
            return

        for option_widget in self.answer_options:
            option_widget.lock(
                is_selected=option_widget.radio is selected_button,
                is_correct=option_widget.answer_value == record.question.answer,
            )

        self._set_feedback(self._format_feedback(record))
        self.next_button.setEnabled(True)

        if self.engine.current_number == self.engine.total_questions:
            self.next_button.setText("Показать результат")

    def go_next_question(self) -> None:
        if self.engine is None:
            return

        try:
            has_next = self.engine.move_next()
        except TestEngineError as exc:
            self._warn("Пока рано", str(exc))
            return

        if has_next:
            self._show_current_question()
        else:
            self._show_result()

    def _show_result(self) -> None:
        if self.engine is None:
            return

        result = self.engine.get_result()
        self.progress_label.setText("Тест завершён")
        self.question_label.setText("Итог")
        self.next_button.setText("Следующий вопрос")
        self.next_button.setEnabled(False)
        self._clear_options()
        self.options_box.setVisible(False)

        result_text = (
            f"Правильных ответов: {result.correct}\n"
            f"Ошибок: {result.wrong}\n"
            f"Результат: {result.percent:.1f}%"
        )
        if result.mistakes:
            result_text += "\n\nВопросы с ошибками:\n"
            for number, mistake in enumerate(result.mistakes, start=1):
                result_text += (
                    f"{number}. {mistake.question.text}\n"
                    f"   Твой ответ: {mistake.selected_answer}\n"
                    f"   Правильный ответ: {mistake.question.answer}\n"
                    f"   Лекция: {mistake.question.lecture_title}\n"
                )
        else:
            result_text += "\n\nОшибок нет."

        self._set_feedback(result_text)

    def _clear_options(self) -> None:
        if self.answer_group is not None:
            self.answer_group.deleteLater()

        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.answer_options.clear()
        self.answer_group = None

    def _format_feedback(self, record: AnswerRecord) -> str:
        question = record.question
        status = "Верно." if record.is_correct else "Ошибка."
        text = (
            f"{status}\n"
            f"Правильный ответ: {question.answer}\n"
            f"Лекция: {question.lecture_title} ({question.lecture_id})"
        )
        if question.explanation:
            text += f"\nПояснение: {question.explanation}"
        return text

    def _set_feedback(self, text: str) -> None:
        self.feedback_text.setPlainText(text)
        self.feedback_text.moveCursor(QTextCursor.Start)

    def _show_warnings(self, warnings: list[str]) -> None:
        message = QMessageBox(self)
        message.setIcon(QMessageBox.Warning)
        message.setWindowTitle("Предупреждения при загрузке")
        message.setText("Некоторые вопросы или файлы пришлось пропустить.")
        message.setDetailedText("\n".join(warnings))
        message.exec()

    def _info(self, title: str, text: str) -> None:
        QMessageBox.information(self, title, text)

    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def _error(self, title: str, text: str) -> None:
        QMessageBox.critical(self, title, text)
