from __future__ import annotations

from dataclasses import dataclass, field
import random

from .text_processing import Exercise, TextCorpus, create_fill_in_the_blank, normalize_word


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
    answered_count: int = 0
    correct_count: int = 0
    wrong_count: int = 0
    shown_sentences: set[str] = field(default_factory=set)
    rng: random.Random = field(default_factory=random.Random, repr=False)

    def load_corpus(self, corpus: TextCorpus) -> None:
        self.corpus = corpus
        self.current_exercise = None
        self.mistakes = []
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
