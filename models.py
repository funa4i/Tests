from dataclasses import dataclass, field


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    options: list[str]
    answer: str
    explanation: str
    lecture_id: str
    lecture_title: str


@dataclass(frozen=True)
class TestQuestion:
    question: Question
    options: list[str]


@dataclass
class AnswerRecord:
    question: Question
    selected_answer: str
    is_correct: bool


@dataclass
class TestResult:
    total: int
    correct: int
    mistakes: list[AnswerRecord] = field(default_factory=list)

    @property
    def wrong(self) -> int:
        return self.total - self.correct

    @property
    def percent(self) -> float:
        if self.total == 0:
            return 0.0
        return self.correct / self.total * 100
