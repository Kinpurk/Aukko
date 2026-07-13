from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
import random

from .text_processing import BLANK, Exercise, TextCorpus, create_fill_in_the_blank, normalize_word


@dataclass(frozen=True)
class AnswerResult:
    selected_answer: str
    is_correct: bool
    correct_answer: str
    mistake: MistakeRecord | None


@dataclass(frozen=True)
class MistakeRecord:
    sentence: str
    prompt: str
    correct_answer: str
    selected_answer: str


@dataclass(frozen=True)
class ReviewRecord:
    sentence: str
    prompt: str
    correct_answer: str
    selected_answer: str
    is_correct: bool


@dataclass(frozen=True)
class QuizStats:
    total_sentences: int
    mistakes: int
    answered: int
    correct: int
    wrong: int


@dataclass
class QuizSession:
    corpus: TextCorpus | None = None
    current_exercise: Exercise | None = None
    mistakes: list[MistakeRecord] = field(default_factory=list)
    review_records: list[ReviewRecord] = field(default_factory=list)
    answered_count: int = 0
    correct_count: int = 0
    wrong_count: int = 0
    shown_sentences: set[str] = field(default_factory=set)
    rng: random.Random = field(default_factory=random.Random, repr=False)

    def load_corpus(self, corpus: TextCorpus) -> None:
        self.corpus = corpus
        self.current_exercise = None
        self.mistakes = []
        self.review_records = []
        self.answered_count = 0
        self.correct_count = 0
        self.wrong_count = 0
        self.shown_sentences = set()

    def next_exercise(self) -> Exercise | None:
        if self.corpus is None:
            return None

        available_sentences = tuple(sentence for sentence in self.corpus.sentences if sentence not in self.shown_sentences)
        if not available_sentences:
            self.shown_sentences = set()
            available_sentences = self.corpus.sentences

        candidates = list(available_sentences)
        self.rng.shuffle(candidates)

        for sentence in candidates:
            exercise = create_fill_in_the_blank(sentence, self.corpus.words, self.rng)
            if exercise is not None:
                self.current_exercise = exercise
                self.shown_sentences.add(sentence)
                return exercise

        return None

    def check_answer(self, selected_answer: str) -> AnswerResult | None:
        if self.current_exercise is None:
            return None

        is_correct = normalize_word(selected_answer) == self.current_exercise.normalized_answer
        self.answered_count += 1
        mistake: MistakeRecord | None = None

        if is_correct:
            self.correct_count += 1
            self.review_records.append(
                ReviewRecord(
                    sentence=self.current_exercise.sentence,
                    prompt=self.current_exercise.prompt,
                    correct_answer=self.current_exercise.answer,
                    selected_answer=selected_answer,
                    is_correct=True,
                )
            )
        else:
            self.wrong_count += 1
            mistake = MistakeRecord(
                sentence=self.current_exercise.sentence,
                prompt=self.current_exercise.prompt,
                correct_answer=self.current_exercise.answer,
                selected_answer=selected_answer,
            )
            self.mistakes.append(mistake)

        return AnswerResult(
            selected_answer=selected_answer,
            is_correct=is_correct,
            correct_answer=self.current_exercise.answer,
            mistake=mistake,
        )

    def stats(self) -> QuizStats:
        return QuizStats(
            total_sentences=len(self.corpus.sentences) if self.corpus else 0,
            mistakes=len(self.mistakes),
            answered=self.answered_count,
            correct=self.correct_count,
            wrong=self.wrong_count,
        )

    def corrected_sentences(self) -> tuple[str, ...]:
        return collect_corrected_sentences(self.review_records)

    def clear_review_records(self) -> None:
        self.review_records = []

    def remove_review_record_at(self, index: int) -> None:
        if 0 <= index < len(self.review_records):
            del self.review_records[index]

    def clear_mistakes(self) -> None:
        self.mistakes = []

    def remove_mistake_at(self, index: int) -> None:
        if 0 <= index < len(self.mistakes):
            del self.mistakes[index]


DEFAULT_EXPORT_FILENAME = "sentences.txt"
WORD_HIGHLIGHT = "--"


ReviewItem = MistakeRecord | ReviewRecord


def corrected_sentence_parts(record: ReviewItem) -> tuple[str, str, str]:
    before, after = record.prompt.split(BLANK, 1)
    return before, record.correct_answer, after


def format_highlighted_word(word: str) -> str:
    return f"{WORD_HIGHLIGHT}{word}{WORD_HIGHLIGHT}"


def format_mistake_for_export(record: ReviewItem, index: int) -> str:
    before, correct, after = corrected_sentence_parts(record)
    return f"{index}. {before}{format_highlighted_word(correct)}{after}"


def collect_corrected_sentences(records: Sequence[ReviewItem]) -> tuple[str, ...]:
    return tuple(record.sentence for record in records)


def format_sentences_for_export(records: Sequence[ReviewItem]) -> str:
    return "\n".join(format_mistake_for_export(record, index) for index, record in enumerate(records, 1))


def save_sentences_to_file(records: Sequence[ReviewItem], file_path: str) -> None:
    Path(file_path).write_text(format_sentences_for_export(records), encoding="utf-8")
